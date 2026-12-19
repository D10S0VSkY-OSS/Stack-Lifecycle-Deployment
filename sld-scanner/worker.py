# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Security-scan worker (queue: scans).

Two kinds of scan, both writing to the scan_results table (same shape, so the
existing UI renders either):
- "account scan": runs the posture scanner against a live cloud account using its stored
  (vault-encrypted) credentials.
- "iac scan": clones a stack's git repo and runs a static IaC scanner
  against its terraform — no cloud creds needed.

The security agent reads these results.
"""

import ast
import base64
import ipaddress
import socket
import csv
import datetime
import glob
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
from contextlib import contextmanager

from celery import Celery
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, text

log = logging.getLogger(__name__)

# --- Config (shares the platform's broker/backend/DB/vault) ------------------
# Credentials URL-encoded so reserved chars in the password don't break the URLs.
BROKER = "{scheme}://{u}:{p}@{h}:{port}//".format(
    scheme=os.getenv("BROKER_TYPE", "amqp"),
    u=urllib.parse.quote(os.getenv("BROKER_USER", "admin"), safe=""),
    p=urllib.parse.quote(os.getenv("BROKER_PASSWD", "admin"), safe=""),
    h=os.getenv("BROKER_SERVER", "rabbit"),
    port=os.getenv("BROKER_SERVER_PORT", "5672"),
)
BACKEND = "redis://{h}/0".format(h=os.getenv("BACKEND_SERVER", "redis"))
DB_URL = "{engine}://{u}:{p}@{h}:{port}/{db}".format(
    engine=os.getenv("DB_ENGINE", "postgresql+psycopg"),
    u=urllib.parse.quote(os.getenv("DB_USERNAME", "root"), safe=""),
    p=urllib.parse.quote(os.getenv("DB_PASS", "123"), safe=""),
    h=os.getenv("DB_HOST", "pgdb"),
    port=os.getenv("DB_PORT", "5432"),
    db=os.getenv("DB_NAME", "restapi"),
)
SECRET_VAULT = os.getenv("SLD_SECRET_VAULT")
if not SECRET_VAULT:
    raise RuntimeError("SLD_SECRET_VAULT must be set (must match the platform vault key).")
SCAN_TIMEOUT = int(os.getenv("SLD_SCAN_TIMEOUT", "1800"))

celery_app = Celery("scanner", broker=BROKER, backend=BACKEND)
_engine = create_engine(DB_URL, pool_pre_ping=True, pool_recycle=280)
_fernet = Fernet(SECRET_VAULT.encode() if isinstance(SECRET_VAULT, str) else SECRET_VAULT)


def _decrypt(value):
    if value is None:
        return None
    try:
        return _fernet.decrypt(value.encode() if isinstance(value, str) else value).decode()
    except Exception as err:
        # Never pass the still-encrypted ciphertext through as a credential — that
        # used to reach AWS as the access key and fail with a confusing
        # InvalidClientTokenId. Fail loudly: the vault key changed, so the stored
        # credentials can't be decrypted and the cloud account must be re-saved.
        raise RuntimeError(
            "Could not decrypt the stored cloud credentials (SLD_SECRET_VAULT changed since "
            "they were saved). Re-save the cloud account's credentials, then re-run the scan."
        ) from err


_SET_TENANT = text("SELECT set_config('sld.workspace_id', :ws, true)")


class MissingWorkspace(RuntimeError):
    pass


def job_workspace(payload) -> str:
    """Every job names its workspace; without one it touches no row (fail closed)."""
    workspace_id = str(payload.get("workspace_id") or "")
    if not workspace_id:
        raise MissingWorkspace("job payload without workspace_id refused")
    return workspace_id


@contextmanager
def _tenant(workspace_id):
    """One transaction that sees only this workspace's rows: the RLS setting is
    local to it, and every statement also filters workspace_id itself."""
    with _engine.begin() as conn:
        if conn.dialect.name == "postgresql":
            conn.execute(_SET_TENANT, {"ws": str(workspace_id)})
        yield conn


def _update_row(table, workspace_id, row_id, fields):
    fields = {**fields, "updated_at": datetime.datetime.now(datetime.UTC).replace(tzinfo=None)}
    sets = ", ".join(f"{k} = :{k}" for k in fields)
    with _tenant(workspace_id) as conn:
        conn.execute(
            text(f"UPDATE {table} SET {sets} WHERE id = :id AND workspace_id = :ws"),
            {"id": row_id, "ws": str(workspace_id), **fields},
        )


def _update(workspace_id, scan_id, **fields):
    _update_row("scan_results", workspace_id, scan_id, fields)


def _account(workspace_id, provider, account_id):
    """The account by its v1 id: since P5 a binding of a cloud account, whose
    credentials are one Fernet-sealed JSON document. Only the job's workspace."""
    with _tenant(workspace_id) as conn:
        row = (
            conn.execute(
                text(
                    "SELECT a.sealed_secret, a.region, a.settings FROM cloud_account_bindings b "
                    "JOIN cloud_accounts a ON a.id = b.account_id "
                    "WHERE b.provider = :provider AND b.legacy_id = :id AND a.workspace_id = :ws"
                ),
                {"provider": provider, "id": account_id, "ws": str(workspace_id)},
            )
            .mappings()
            .first()
        )
    if not row:
        raise RuntimeError(f"{provider.upper()} account not found")
    sealed = _decrypt(row["sealed_secret"])
    credentials = (json.loads(sealed) if sealed else {}).get("credentials") or {}
    settings = row["settings"] or {}
    if isinstance(settings, str):
        settings = json.loads(settings)
    return credentials, settings, row["region"]


def _aws_env(workspace_id, account_id, _workdir):
    credentials, _settings, region = _account(workspace_id, "aws", account_id)
    env = {
        "AWS_ACCESS_KEY_ID": credentials.get("access_key_id") or "",
        "AWS_SECRET_ACCESS_KEY": credentials.get("secret_access_key") or "",
        "AWS_DEFAULT_REGION": region or "us-east-1",
    }
    return env, ["--region", env["AWS_DEFAULT_REGION"]]


_GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"


def _keyfile(text_value):
    """A service-account key only. The API stores it as str(dict) (v1 form; literal_eval
    reads literals, never code). Other credential types (external_account...) can make
    the client read local files or call any URL, so they are refused."""
    try:
        key = json.loads(text_value)
    except ValueError:
        key = ast.literal_eval(text_value)
    if not (
        isinstance(key, dict)
        and key.get("type") == "service_account"
        and all(key.get(k) for k in ("private_key", "client_email"))
        and key.get("token_uri", _GOOGLE_TOKEN_URI) == _GOOGLE_TOKEN_URI
    ):
        raise RuntimeError("GCP key must be a service account key")
    # Only the fields a key needs: universe_domain and the like could redirect the token.
    fields = ("type", "project_id", "private_key_id", "private_key", "client_email", "client_id")
    return {k: key[k] for k in fields if k in key} | {"token_uri": _GOOGLE_TOKEN_URI}


def _gcp_env(workspace_id, account_id, workdir):
    credentials, _settings, _region = _account(workspace_id, "gcp", account_id)
    keyfile = credentials.get("gcloud_keyfile_json")
    if not keyfile:
        raise RuntimeError("GCP account has no key")
    path = os.path.join(workdir, "key.json")
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as fh:
        json.dump(_keyfile(keyfile), fh)
    return {"GOOGLE_APPLICATION_CREDENTIALS": path}, ["--credentials-file", path]


def _azure_env(workspace_id, account_id, _workdir):
    credentials, settings, _region = _account(workspace_id, "azure", account_id)
    env = {
        "AZURE_CLIENT_ID": credentials.get("client_id") or "",
        "AZURE_CLIENT_SECRET": credentials.get("client_secret") or "",
        "AZURE_TENANT_ID": settings.get("tenant_id") or "",
    }
    args = ["--sp-env-auth"]
    if settings.get("subscription_id"):
        args += ["--subscription-ids", settings["subscription_id"]]
    return env, args


def _scanner_base_env():
    """What the scanner needs from the worker; never its database or vault secrets."""
    keep = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY")
    return {k: os.environ[k] for k in keep if k in os.environ}


_NO_PROXY = {
    "HTTPS_PROXY": "",
    "HTTP_PROXY": "",
    "https_proxy": "",
    "http_proxy": "",
    "NO_PROXY": "*",
}


def _kube_trusted(host, port):
    listed = {
        h.strip().lower() for h in os.getenv("SLD_KUBE_API_ALLOWLIST", "").split(",") if h.strip()
    }
    return host in listed or f"{host}:{port}" in listed


_EMBEDS_IPV4 = [ipaddress.ip_network(n) for n in ("64:ff9b::/96", "64:ff9b:1::/48", "2002::/16")]


def _public_ip(address):
    """The API's own rule (safe_http._public), and no IPv6 form that wraps an IPv4 address
    (mapped, NAT64, 6to4), which could reach a private one."""
    try:
        ip = ipaddress.ip_address(address.split("%")[0])
    except ValueError:
        return False
    wraps = ip.version == 6 and (ip.ipv4_mapped or any(ip in net for net in _EMBEDS_IPV4))
    return ip.is_global and not (ip.is_multicast or ip.is_reserved or wraps)


def _pinned_server(server):
    """(https://<checked address>:port, host name) of a cluster's API server, as the API
    checks it: every address public unless the operator lists the host, and the scan goes
    to the address that was checked, so a second DNS answer cannot point it elsewhere."""
    parts = urllib.parse.urlsplit(server)
    try:
        port = parts.port or 443
    except ValueError:
        raise RuntimeError("the cluster's server has a bad port") from None
    host = (parts.hostname or "").lower().rstrip(".")
    if parts.scheme != "https" or not host or parts.username:
        raise RuntimeError("the cluster's server must be https://host[:port]")
    try:
        addresses = [
            info[4][0] for info in socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
        ]
    except OSError:
        raise RuntimeError("the cluster's server does not resolve") from None
    public = all(_public_ip(a) for a in addresses)
    if not addresses or not (public or _kube_trusted(host, port)):
        raise RuntimeError("the cluster's server resolves to a non-public address")
    shown = f"[{addresses[0]}]" if ":" in addresses[0] else addresses[0]
    return f"https://{shown}:{port}", host


def _kube_env(workspace_id, account_id, workdir):
    """A kubeconfig with only the account's server, pinned CA and bearer token: no exec or
    auth-provider plugin can run, and it lives in the run's own folder."""
    credentials, settings, _ = _account(workspace_id, "kubernetes", account_id)
    server, ca, token = settings.get("server"), settings.get("ca_cert"), credentials.get("token")
    if not (server and ca and token):
        raise RuntimeError("Kubernetes account has incomplete credentials")
    pinned, host = _pinned_server(server)
    cluster = {
        "server": pinned,
        "tls-server-name": host,  # the certificate is still checked against the host name
        "certificate-authority-data": base64.b64encode(ca.encode()).decode(),
    }
    config = {
        "apiVersion": "v1",
        "kind": "Config",
        "clusters": [{"name": "scan", "cluster": cluster}],
        "users": [{"name": "scan", "user": {"token": token}}],
        "contexts": [{"name": "scan", "context": {"cluster": "scan", "user": "scan"}}],
        "current-context": "scan",
    }
    path = os.path.join(workdir, "kubeconfig")
    with open(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600), "w") as fh:
        json.dump(config, fh)  # JSON is YAML: the kubeconfig loader reads it as is
    # The audit reads KUBECONFIG only; no proxy may stand between it and the checked address.
    return {"KUBECONFIG": path, "HOME": workdir, **_NO_PROXY}, []


# provider -> (env, extra CLI args) for a cloud-account scan; files go under workdir.
_SCAN_ENV = {"aws": _aws_env, "gcp": _gcp_env, "azure": _azure_env, "kubernetes": _kube_env}


def _build(provider, outdir, extra=()):
    # -z / --ignore-exit-code-3: a scan that merely has failed findings exits 0.
    if provider not in _CLOUD_SCANNED:
        raise RuntimeError(f"Unsupported provider {provider}")
    # AWS scans only the account's region (faster + matches the account).
    return ["prowler", provider, "-M", "csv", "--output-directory", outdir, "-z", *extra]


def _get(row, *names):
    for n in names:
        for key in (n, n.upper(), n.lower()):
            if key in row and row[key]:
                return row[key]
    return ""


def _parse_results(outdir):
    """Parse the scan CSV into structured findings + counts (provider-agnostic).

    Returns (pass_count, fail_count, summary_json) where summary_json is a
    compact, frontend-ready model: severity breakdown + the failing findings.
    """
    passc = failc = 0
    severity = {"critical": 0, "high": 0, "medium": 0, "low": 0, "informational": 0}
    findings = []
    for path in glob.glob(os.path.join(outdir, "*.csv")):
        try:
            with open(path, newline="") as fh:
                sample = fh.read(2048)
                fh.seek(0)
                delim = ";" if sample.count(";") >= sample.count(",") else ","
                for r in csv.DictReader(fh, delimiter=delim):
                    status = _get(r, "STATUS", "status").strip().upper()
                    if status == "PASS":
                        passc += 1
                    elif status == "FAIL":
                        failc += 1
                        sev = _get(r, "SEVERITY", "severity").strip().lower() or "informational"
                        if sev in severity:
                            severity[sev] += 1
                        if len(findings) < 300:
                            findings.append(
                                {
                                    "severity": sev,
                                    "service": _get(r, "SERVICE_NAME", "service_name", "SERVICE"),
                                    "check_id": _get(r, "CHECK_ID", "check_id"),
                                    "check": _get(r, "CHECK_TITLE", "check_title", "CHECK_ID"),
                                    "region": _get(r, "REGION", "region", "LOCATION"),
                                    "resource": _get(
                                        r, "RESOURCE_UID", "resource_uid", "RESOURCE_ID"
                                    ),
                                    "detail": _get(r, "STATUS_EXTENDED", "status_extended")[:400],
                                    "risk": _get(r, "RISK", "risk")[:400],
                                    "remediation": _get(
                                        r,
                                        "REMEDIATION_RECOMMENDATION_TEXT",
                                        "remediation_recommendation_text",
                                    )[:500],
                                    "remediation_url": _get(
                                        r,
                                        "REMEDIATION_RECOMMENDATION_URL",
                                        "remediation_recommendation_url",
                                    ),
                                }
                            )
        except Exception:
            continue
    _SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "informational": 4}
    findings.sort(key=lambda f: _SEV_ORDER.get(f["severity"], 9))
    summary = _fit_summary(severity, failc, findings)
    return passc, failc, summary


# Kubernetes: Polaris audits the workloads through the API only (read-only, nothing is
# installed in the cluster). Its JSON holds checks per workload, pod and container.
_POLARIS_SEVERITY = {"danger": "high", "warning": "medium"}  # "ignore" is not a finding


def _polaris(_provider, outdir, extra=()):
    report = os.path.join(outdir, "polaris.json")
    return ["polaris", "audit", *extra, "--format", "json", "--output-file", report]


def _polaris_checks(item):
    """(checks, container) of a workload: its own, its pod's and each container's."""
    pod = item.get("PodResult") or {}
    yield item.get("Results") or {}, ""
    yield pod.get("Results") or {}, ""
    yield from (
        (c.get("Results") or {}, c.get("Name", "")) for c in pod.get("ContainerResults") or []
    )


def _polaris_finding(item, container, check):
    where = "/".join(filter(None, (item.get("Kind"), item.get("Namespace"), item.get("Name"))))
    return {
        "severity": _POLARIS_SEVERITY[check.get("Severity")],
        "service": check.get("Category", ""),
        "check": check.get("Message", check.get("ID", "")),
        "region": item.get("Namespace", ""),
        "resource": f"{where} ({container})" if container else where,
        "detail": str(check.get("Details") or "")[:400],
        "risk": "",
        "remediation": "",
        "remediation_url": "",
    }


def _parse_polaris(outdir):
    """Same (pass, fail, summary) as _parse_results; a missing report scores nothing."""
    path = os.path.join(outdir, "polaris.json")
    if not os.path.exists(path):
        return 0, 0, json.dumps({"severity": {}, "findings": []})
    with open(path) as fh:
        report = json.load(fh)
    checked = [
        (item, container, check)
        for item in report.get("Results") or []
        for checks, container in _polaris_checks(item)
        for check in checks.values()
    ]
    passc = sum(1 for *_, check in checked if check.get("Success"))
    failed = [
        c for c in checked if not c[2].get("Success") and c[2].get("Severity") in _POLARIS_SEVERITY
    ]
    severity = _empty_severity()
    findings = [_polaris_finding(*c) for c in failed]
    for finding in findings:
        severity[finding["severity"]] += 1
    return _finalize(severity, findings, passc)


def _fit_summary(severity, fail_total, findings, limit=2_000_000):
    """Serialize a VALID JSON summary that fits the DB column.

    Keeps the highest-severity findings first and drops the tail (never slicing
    the JSON string) so the result is always parseable by the frontend; records
    how many were omitted.
    """
    kept = list(findings)
    while True:
        payload = {
            "severity": severity,
            "shown": len(kept),
            "total_fail": fail_total,
            "findings": kept,
        }
        text = json.dumps(payload)
        if len(text) <= limit or not kept:
            return text
        # Drop ~10% of the lowest-priority (tail) findings and retry.
        kept = kept[: max(1, int(len(kept) * 0.9)) - 1]


# ---------------------------------------------------------------------------
# Static IaC scanning of a stack's terraform source. Unlike
# An account scan (live), these clone the stack's git repo and analyse the
# .tf files — no cloud credentials needed. Results land in the same scan_results
# shape (severity breakdown + findings) so the existing UI renders them as-is.
# ---------------------------------------------------------------------------
IAC_SCAN_TIMEOUT = int(os.getenv("SLD_IAC_TIMEOUT", "900"))
_CLOUD_SCANNED = ("aws", "gcp", "azure")
_SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "informational": 4}


def _stack_source(workspace_id, stack_id):
    """(git_repo, branch, project_path) for a stack of the job's workspace."""
    with _tenant(workspace_id) as conn:
        row = (
            conn.execute(
                text(
                    "SELECT git_repo, branch, project_path FROM stacks"
                    " WHERE id = :id AND workspace_id = :ws"
                ),
                {"id": stack_id, "ws": str(workspace_id)},
            )
            .mappings()
            .first()
        )
    if not row or not row["git_repo"]:
        raise RuntimeError("Stack not found or has no git repo")
    return row["git_repo"], (row["branch"] or "main"), (row["project_path"] or "")


_BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]+$")


def _resolve_git_token(git_repo: str, workspace_id) -> str:
    """Token for cloning a private repo, from a matching gitlab/github
    integration (host of the repo == host of the integration's base_url, or the
    provider default). Decrypted with the platform vault key. Empty for public
    repos / no match — same host-scoping as the API's resolve_git_token. Only the
    job's workspace's integrations count: a token never crosses tenants."""
    host = (urllib.parse.urlparse(git_repo).hostname or "").lower().rstrip(".")
    if not host:
        return ""
    defaults = {"github": "github.com", "gitlab": "gitlab.com"}
    try:
        with _tenant(workspace_id) as conn:
            rows = (
                conn.execute(
                    text(
                        "SELECT provider, base_url, token FROM integrations "
                        "WHERE provider IN ('gitlab','github') AND workspace_id = :ws"
                    ),
                    {"ws": str(workspace_id)},
                )
                .mappings()
                .all()
            )
    except Exception as err:
        log.warning("[iac-scan] could not read integrations for token: %s", err)
        return ""
    for r in rows:
        ihost = (
            (urllib.parse.urlparse(r["base_url"]).hostname or "").lower().rstrip(".")
            if r["base_url"]
            else ""
        )
        if not ihost:
            ihost = defaults.get(r["provider"], "")
        if ihost and ihost == host:
            try:
                return _decrypt(r["token"]) or ""
            except Exception as err:
                log.warning("[iac-scan] failed to decrypt integration token: %s", err)
                return ""
    return ""


def _authed_url(git_repo: str, token: str) -> str:
    """Inject a token into an https git URL as oauth2:<token>@host (works for
    GitLab PATs/project tokens and GitHub tokens). Returns the URL unchanged for
    non-https or when there's no token."""
    if not token or not git_repo.startswith("https://"):
        return git_repo
    parts = urllib.parse.urlparse(git_repo)
    netloc = f"oauth2:{urllib.parse.quote(token, safe='')}@{parts.netloc}"
    return urllib.parse.urlunparse(parts._replace(netloc=netloc))


def _trusted_git_hosts() -> set[str]:
    raw = os.environ.get("SLD_GIT_TRUSTED_HOSTS", "")
    return {host.strip().lower() for host in raw.split(",") if host.strip()}


def _repo_env(git_repo: str) -> dict:
    """git's environment for the stack's repo, by the API's rule: git:// (plain) only from
    the hosts in SLD_GIT_TRUSTED_HOSTS; https only to public addresses, pinned so a second
    DNS answer or a redirect cannot send git elsewhere. ssh and the rest are refused."""
    parts = urllib.parse.urlsplit(git_repo)
    host = (parts.hostname or "").lower().rstrip(".")
    # GIT_TERMINAL_PROMPT=0: a private repo fails fast instead of waiting for a password.
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "https:git"}
    plain = parts.scheme == "git" and "@" not in parts.netloc and not parts.query
    if plain and host in _trusted_git_hosts():
        return env
    if parts.scheme != "https" or not host:
        raise RuntimeError("Unsupported git repo (expected https:// or git:// from a trusted host)")
    try:
        port = parts.port or 443
        found = [i[4][0] for i in socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)]
    except (ValueError, OSError):
        raise RuntimeError("the repository's host does not resolve") from None
    if not found or not all(map(_public_ip, found)):
        raise RuntimeError("the repository's host resolves to a non-public address")
    shown = f"[{found[0]}]" if ":" in found[0] else found[0]
    config = [("http.followRedirects", "false"), ("http.curloptResolve", f"{host}:{port}:{shown}")]
    env["GIT_CONFIG_COUNT"] = str(len(config))
    for i, (key, value) in enumerate(config):
        env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"] = key, value
    return env


def _clone(git_repo, branch, workdir, workspace_id):
    """Shallow-clone the stack repo; return the directory to scan.

    git_repo/branch originate from the stack record (admin-managed), but we still
    validate them and pass `--` before the positionals so a value beginning with
    `-` can't be smuggled in as a git flag (argument injection). Private repos are
    cloned with a token resolved from a matching gitlab/github integration."""
    env = _repo_env(git_repo)
    if not _BRANCH_RE.match(branch):
        raise RuntimeError("Invalid branch name")
    token = _resolve_git_token(git_repo, workspace_id)
    host = urllib.parse.urlparse(git_repo).hostname or ""
    log.info(
        "[iac-scan] cloning %s (branch=%s) auth=%s", host, branch, "token" if token else "anonymous"
    )
    clone_url = _authed_url(git_repo, token)
    cmd = ["git", "clone", "--depth", "1", "--branch", branch, "--", clone_url, workdir]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300, env=env)
    if proc.returncode != 0 and "Remote branch" in (proc.stderr or ""):
        # The stack's branch is gone (a merged and deleted feature branch): scan the
        # repo's default branch instead of failing. The stack record should be fixed,
        # but a dead branch must not leave the stack unscanned.
        log.warning(
            "[iac-scan] branch '%s' is gone from the remote, scanning the default branch",
            branch,
        )
        cmd = ["git", "clone", "--depth", "1", "--", clone_url, workdir]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300, env=env)
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout)[-300:]
        if token:
            msg = msg.replace(token, "***")  # never leak the token in error text
        raise RuntimeError(f"git clone failed: {msg}")


def _empty_severity():
    return {"critical": 0, "high": 0, "medium": 0, "low": 0, "informational": 0}


def _finalize(severity, findings, passc):
    findings.sort(key=lambda f: _SEV_ORDER.get(f["severity"], 9))
    failc = len(findings)
    return passc, failc, _fit_summary(severity, failc, findings)


def _run_default_iac(scan_dir):
    """Run the default scanner against terraform in scan_dir; parse JSON into our shape."""
    proc = subprocess.run(
        ["checkov", "-d", scan_dir, "-o", "json", "--compact", "--quiet"],
        capture_output=True,
        text=True,
        timeout=IAC_SCAN_TIMEOUT,
    )
    out = (proc.stdout or "").strip()
    if not out:
        raise RuntimeError((proc.stderr or "checkov produced no output")[-400:])
    data = json.loads(out)
    # It emits a single object, or a list (one per framework). Normalize.
    blocks = data if isinstance(data, list) else [data]
    severity, findings, passc = _empty_severity(), [], 0
    for block in blocks:
        results = (block or {}).get("results", {})
        passc += len(results.get("passed_checks", []))
        for c in results.get("failed_checks", []):
            sev = (c.get("severity") or "medium").lower()
            if sev not in severity:
                sev = "medium"
            severity[sev] += 1
            if len(findings) < 300:
                fp = c.get("file_path") or ""
                lines = c.get("file_line_range") or []
                loc = f"{fp}:{lines[0]}" if fp and lines else fp
                findings.append(
                    {
                        "severity": sev,
                        "service": (block or {}).get("check_type", "terraform"),
                        "check": c.get("check_name") or c.get("check_id") or "",
                        "region": "",
                        "resource": c.get("resource") or "",
                        "detail": loc[:400],  # the tool's own check ids stay out of the UI
                        "risk": "",
                        "remediation": "",
                        "remediation_url": c.get("guideline") or "",
                    }
                )
    return _finalize(severity, findings, passc)


def _run_alternative_iac(scan_dir):
    """Run the alternative scanner against scan_dir; parse JSON into shape."""
    if not shutil.which("trivy"):
        raise RuntimeError(
            "This scanner is not installed in this image: use the default one, or "
            "install it in a derived image."
        )
    proc = subprocess.run(
        ["trivy", "config", "--quiet", "-f", "json", scan_dir],
        capture_output=True,
        text=True,
        timeout=IAC_SCAN_TIMEOUT,
    )
    out = (proc.stdout or "").strip()
    if not out:
        raise RuntimeError((proc.stderr or "trivy produced no output")[-400:])
    data = json.loads(out)
    severity, findings, passc = _empty_severity(), [], 0
    for res in data.get("Results", []) or []:
        for m in res.get("Misconfigurations", []) or []:
            status = (m.get("Status") or "").upper()
            if status == "PASS":
                passc += 1
                continue
            sev = (m.get("Severity") or "MEDIUM").lower()
            if sev not in severity:
                sev = "medium"
            severity[sev] += 1
            if len(findings) < 300:
                cause = m.get("CauseMetadata") or {}
                findings.append(
                    {
                        "severity": sev,
                        "service": res.get("Type", "terraform"),
                        "check": m.get("Title") or m.get("ID") or "",
                        "region": "",
                        "resource": f"{res.get('Target', '')} {cause.get('Resource', '')}".strip(),
                        "detail": (m.get("Description") or "")[:400],
                        "risk": (m.get("Message") or "")[:400],
                        "remediation": (m.get("Resolution") or "")[:500],
                        "remediation_url": m.get("PrimaryURL") or "",
                    }
                )
    return _finalize(severity, findings, passc)


_IAC_RUNNERS = {"checkov": _run_default_iac, "trivy": _run_alternative_iac}


@celery_app.task(name="iac scan")
def iac_scan(payload):
    ws = job_workspace(payload)
    scan_id = payload["scan_id"]
    stack_id = payload["stack_id"]
    scanner = (payload.get("scanner") or "checkov").lower()
    runner = _IAC_RUNNERS.get(scanner)
    _update(ws, scan_id, status="RUNNING")
    if runner is None:
        _update(
            ws,
            scan_id,
            status="FAILED",
            summary=json.dumps(
                {"severity": {}, "findings": [], "error": f"Unknown scanner {scanner}"}
            ),
        )
        return {"scan_id": scan_id, "status": "FAILED", "error": "unknown scanner"}
    workdir = tempfile.mkdtemp(prefix="iac-")
    try:
        git_repo, branch, project_path = _stack_source(ws, stack_id)
        _clone(git_repo, branch, workdir, ws)
        scan_dir = os.path.join(workdir, project_path) if project_path else workdir
        passc, failc, summary = runner(scan_dir)
        _update(ws, scan_id, status="SUCCESS", pass_count=passc, fail_count=failc, summary=summary)
        return {"scan_id": scan_id, "status": "SUCCESS", "pass": passc, "fail": failc}
    except Exception as err:
        _update(
            ws,
            scan_id,
            status="FAILED",
            summary=json.dumps({"severity": {}, "findings": [], "error": str(err)[:800]}),
        )
        return {"scan_id": scan_id, "status": "FAILED", "error": str(err)}
    finally:
        subprocess.run(["rm", "-rf", workdir], check=False)


# ---------------------------------------------------------------------------
# Governance/cost policies . The API compiles a
# policy document (filters, + destructive actions only in enforce mode) and
# enqueues it here. detect mode = `custodian run --dryrun` (read-only: matches
# resources but never acts). Results land in policy_runs (matched/acted counts +
# a JSON sample of the matched resources).
# ---------------------------------------------------------------------------
POLICY_TIMEOUT = int(os.getenv("SLD_POLICY_TIMEOUT", "900"))


def _update_run(workspace_id, run_id, **fields):
    _update_row("policy_runs", workspace_id, run_id, fields)


# Which raw fields name a resource's id, name, type, place and state, across the three
# clouds (first one present wins). Nothing else of a resource is ever kept: raw output
# carries user data, startup scripts and function environment variables.
_ROW_FIELDS = {
    "id": ("InstanceId", "VolumeId", "SnapshotId", "GroupId", "AllocationId", "VpcId",
           "DBInstanceIdentifier", "FunctionName", "LoadBalancerArn", "UserName", "id",
           "selfLink", "Name", "name", "PublicIp"),
    "name": ("Name", "name", "FunctionName", "DBInstanceIdentifier", "GroupName", "UserName",
             "LoadBalancerName", "displayName"),
    "type": ("InstanceType", "VolumeType", "DBInstanceClass", "Runtime", "Type",
             "machineType", "type", "kind"),
    "location": ("Placement.AvailabilityZone", "AvailabilityZone", "zone", "region",
                 "location"),
    "state": ("State.Name", "DBInstanceStatus", "State", "status", "state",
              "properties.provisioningState"),
}  # fmt: skip
_MAX_ROWS = 200
_MAX_TAGS = 10


def _field(raw, path):
    value = raw
    for part in path.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    return value if isinstance(value, (str, int, float)) else None


def _short(value):
    """A URL-shaped value (GCP zones, machine types) reads as its last segment."""
    text = str(value)
    return text.rsplit("/", 1)[-1] if text.startswith("http") else text


def _tags(raw):
    found = raw.get("Tags") or raw.get("labels") or raw.get("tags") or {}
    pairs = (
        ((t.get("Key"), t.get("Value")) for t in found if isinstance(t, dict))
        if isinstance(found, list)
        else found.items()
    )
    return {str(k)[:80]: str(v)[:80] for k, v in list(pairs)[:_MAX_TAGS] if k}


def _resource_row(raw):
    pick = lambda paths: next((_field(raw, p) for p in paths if _field(raw, p) is not None), "")  # noqa: E731
    row = {key: _short(pick(paths))[:200] for key, paths in _ROW_FIELDS.items()}
    return row | {"tags": _tags(raw)}


def _policy_summary(outdir, policy_name):
    """Read the policy engine's per-policy output: resources.json (what matched) + the count
    of resources an action ran against (enforce mode). Returns a compact,
    size-bounded JSON summary plus matched/acted counts."""
    pol_dir = os.path.join(outdir, policy_name)
    matched, acted = 0, 0
    resources = []
    try:
        with open(os.path.join(pol_dir, "resources.json")) as fh:
            data = json.load(fh)
        matched = len(data)
        for r in data[:_MAX_ROWS]:
            row = _resource_row(r)
            resources.append({"id": row["id"], "name": row["name"], "type": row["type"], "az": row["location"],
                              "tags": row["tags"]})  # fmt: skip
    except FileNotFoundError:
        pass
    # action metadata (enforce): the engine writes action-*.json with the acted resources
    try:
        for path in glob.glob(os.path.join(pol_dir, "action-*.json")):
            with open(path) as fh:
                acted += len(json.load(fh))
    except Exception:
        pass
    summary = json.dumps({"matched": matched, "acted": acted, "resources": resources})[:2_000_000]
    return matched, acted, summary


def _required(env, names, provider):
    """No ambient fallback: missing keys must fail, never pick up another identity."""
    if not all(env.get(name) for name in names):
        raise RuntimeError(f"{provider} account has incomplete credentials")
    return env


def _policy_env_aws(ws, account_id, _workdir, region):
    env, _args = _aws_env(ws, account_id, None)
    _required(env, ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"), "AWS")
    env["AWS_EC2_METADATA_DISABLED"] = "true"  # never the host's instance role
    if region:
        env["AWS_DEFAULT_REGION"] = region
    return env, ["--region", env.get("AWS_DEFAULT_REGION", "us-east-1")]


def _policy_env_gcp(ws, account_id, workdir, _region):
    """The project comes from the service-account key itself."""
    env, _args = _gcp_env(ws, account_id, workdir)
    with open(env["GOOGLE_APPLICATION_CREDENTIALS"]) as fh:
        project = json.load(fh).get("project_id") or ""
    if not project:
        raise RuntimeError("GCP key has no project_id")
    return env | {"GOOGLE_CLOUD_PROJECT": project}, []


def _policy_env_azure(ws, account_id, _workdir, _region):
    """Service principal from the environment; the subscription from the account."""
    _, settings, _ = _account(ws, "azure", account_id)
    env, _args = _azure_env(ws, account_id, None)
    _required(env, ("AZURE_CLIENT_ID", "AZURE_CLIENT_SECRET", "AZURE_TENANT_ID"), "Azure")
    if not settings.get("subscription_id"):
        raise RuntimeError("Azure account has no subscription_id")
    return env | {"AZURE_SUBSCRIPTION_ID": settings["subscription_id"]}, []


def _policy_env(workdir, env):
    """Only the account's own credentials: no worker secrets, and a fresh HOME so no CLI
    profile or token cache on the host (~/.aws, ~/.azure, gcloud) can stand in."""
    home = os.path.join(workdir, "home")
    os.makedirs(home, exist_ok=True)
    return {**_scanner_base_env(), "HOME": home, **env}


# The policy engine's credentials per provider; --region exists only for AWS.
_PROVIDER_ENV = {"aws": _policy_env_aws, "gcp": _policy_env_gcp, "azure": _policy_env_azure}


@celery_app.task(name="policy run")
def policy_run(payload):
    ws = job_workspace(payload)
    run_id = payload["run_id"]
    account_id = payload["account_id"]
    region = payload.get("region") or ""
    policy_doc = payload["policy"]
    mode = (payload.get("mode") or "detect").lower()
    provider = payload.get("provider") or "aws"  # runs queued before GCP/Azure carry none
    policy_name = policy_doc.get("policies", [{}])[0].get("name", "policy")
    _update_run(ws, run_id, status="RUNNING")
    workdir = tempfile.mkdtemp(prefix="policy-")
    try:
        if provider not in _PROVIDER_ENV:
            raise RuntimeError(f"Unsupported provider {provider}")
        env, region_args = _PROVIDER_ENV[provider](ws, account_id, workdir, region)
        policy_file = os.path.join(workdir, "policy.json")
        with open(policy_file, "w") as fh:
            json.dump(policy_doc, fh)
        outdir = os.path.join(workdir, "out")
        # No cache: its 15-minute default would reuse another account's (or workspace's) results.
        cmd = ["custodian", "run", "--cache-period", "0", "-s", outdir, *region_args]
        # detect = dryrun (never executes actions); enforce actually runs them.
        if mode != "enforce":
            cmd.append("--dryrun")
        cmd.append(policy_file)
        proc = subprocess.run(
            cmd,
            env=_policy_env(workdir, env),
            capture_output=True,
            text=True,
            timeout=POLICY_TIMEOUT,
        )
        matched, acted, summary = _policy_summary(outdir, policy_name)
        # The engine exits 0 on success, even with 0 matches. Any other exit is a failure
        # (a denied permission, a bad policy...), even when it left an output dir behind:
        # reporting it as "0 found" would hide a check that never ran.
        if proc.returncode == 0:
            _update_run(
                ws,
                run_id,
                status="SUCCESS",
                matched_count=matched,
                acted_count=acted,
                summary=summary,
            )
            return {"run_id": run_id, "status": "SUCCESS", "matched": matched, "acted": acted}
        _update_run(
            ws,
            run_id,
            status="FAILED",
            matched_count=matched,
            acted_count=acted,  # an enforce run may have acted before it failed
            summary=json.dumps(
                {
                    "matched": matched,
                    "acted": acted,
                    "resources": [],
                    "error": ((proc.stderr or proc.stdout or "")[-800:]).strip(),
                }
            ),
        )
        return {"run_id": run_id, "status": "FAILED"}
    except Exception as err:
        _update_run(
            ws,
            run_id,
            status="FAILED",
            summary=json.dumps(
                {"matched": 0, "acted": 0, "resources": [], "error": str(err)[:800]}
            ),
        )
        return {"run_id": run_id, "status": "FAILED", "error": str(err)}
    finally:
        subprocess.run(["rm", "-rf", workdir], check=False)


INVENTORY_TIMEOUT = 80
_ENGINE_TYPE = re.compile(r"^(aws|gcp|azure)\.[a-z0-9-]{2,40}$")


def _inventory_policy(provider, resource):
    """Only the resource type: no filter, no action, no mode. It can only list."""
    if not _ENGINE_TYPE.match(resource or "") or not resource.startswith(f"{provider}."):
        raise RuntimeError("not a listable resource")
    return {"policies": [{"name": "inventory", "resource": resource}]}


@celery_app.task(name="cloud inventory")
def cloud_inventory(payload):
    """A dry run of an action-free policy; the answer is projected rows, never stored."""
    ws = job_workspace(payload)
    provider, resource = payload.get("provider"), payload.get("resource")
    workdir = tempfile.mkdtemp(prefix="inventory-")
    try:
        policy = _inventory_policy(provider, resource)
        if provider not in _PROVIDER_ENV:
            raise RuntimeError(f"Unsupported provider {provider}")
        env, region_args = _PROVIDER_ENV[provider](ws, payload["account_id"], workdir, None)
        path, outdir = os.path.join(workdir, "policy.json"), os.path.join(workdir, "out")
        with open(path, "w") as fh:
            json.dump(policy, fh)
        cmd = [
            "custodian",
            "run",
            "--dryrun",
            "--cache-period",
            "0",
            "-s",
            outdir,
            *region_args,
            path,
        ]
        proc = subprocess.run(cmd, env=_policy_env(workdir, env), capture_output=True, text=True,
                              timeout=INVENTORY_TIMEOUT)  # fmt: skip
        if proc.returncode != 0:  # a denied permission is an error, never an empty list
            return {"error": ((proc.stderr or proc.stdout or "")[-300:]).strip()}
        with open(os.path.join(outdir, "inventory", "resources.json")) as fh:
            found = json.load(fh)
        return {"total": len(found), "items": [_resource_row(r) for r in found[:_MAX_ROWS]]}
    except Exception as err:
        return {"error": str(err)[:300]}
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


# provider -> (command builder, result parser) of an account scan.
_SCANNERS = {p: (_build, _parse_results) for p in _CLOUD_SCANNED} | {
    "kubernetes": (_polaris, _parse_polaris)
}


@celery_app.task(name="account scan")
def account_scan(payload):
    ws = job_workspace(payload)
    scan_id = payload["scan_id"]
    provider = payload["provider"]
    account_id = payload["account_id"]
    _update(ws, scan_id, status="RUNNING")
    try:
        if provider not in _SCAN_ENV:
            raise RuntimeError(f"Unsupported provider {provider}")
        outdir = tempfile.mkdtemp(prefix="scan-")
        secrets_dir = tempfile.mkdtemp(prefix="scan-auth-")
        try:
            env, extra = _SCAN_ENV[provider](ws, account_id, secrets_dir)
        except Exception:
            shutil.rmtree(secrets_dir, ignore_errors=True)
            raise
        try:
            build, _parse = _SCANNERS[provider]
            proc = subprocess.run(
                build(provider, outdir, extra),
                env={**_scanner_base_env(), **env},
                capture_output=True,
                text=True,
                timeout=SCAN_TIMEOUT,
            )
        finally:
            shutil.rmtree(secrets_dir, ignore_errors=True)  # the key never outlives the run
        passc, failc, summary = _parse(outdir)
        scanned = (passc + failc) > 0
        if proc.returncode == 0 and scanned:
            status = "SUCCESS"
        elif not scanned:
            # No results produced (e.g. authentication failed) — record the error.
            status = "FAILED"
            summary = json.dumps(
                {
                    "severity": {},
                    "findings": [],
                    "error": ((proc.stderr or proc.stdout or "")[-800:]).strip(),
                }
            )
        else:
            status = "SUCCESS"
        # summary is already a valid, size-bounded JSON document (see _fit_summary).
        _update(ws, scan_id, status=status, pass_count=passc, fail_count=failc, summary=summary)
        return {"scan_id": scan_id, "status": status, "pass": passc, "fail": failc}
    except Exception as err:
        _update(
            ws,
            scan_id,
            status="FAILED",
            summary=json.dumps({"severity": {}, "findings": [], "error": str(err)[:800]}),
        )
        return {"scan_id": scan_id, "status": "FAILED", "error": str(err)}
