# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""SSH (VPS) accounts on the worker: SSRF-checked address, pinned host key, a 0600
key file that never reaches a log, and nothing left behind. No real server."""

import logging
import os
import stat
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from config.api import settings
from src.worker.application import run_action as runner
from src.worker.application.ssh_check import check_ssh
from src.worker.application.tool_env import job_credentials
from src.worker.providers.engines import engine_for
from src.worker.runners import job_document
from src.worker.security import ssh_target
from src.worker.security.ssh_target import KEY_FILE, KNOWN_HOSTS, SshRefused
from src.worker.tasks.helpers import run_dir
from test_unit.conftest import with_engine

KEY = Ed25519PrivateKey.generate()
HOST_KEY = (
    Ed25519PrivateKey.generate()
    .public_key()
    .public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH)
    .decode()
)
PASSPHRASE = "s3cret-passphrase"
LOCKED = KEY.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.OpenSSH,
    serialization.BestAvailableEncryption(PASSPHRASE.encode()),
).decode()


def _enc(value: str) -> str:
    return Fernet(settings.SECRET_VAULT).encrypt(value.encode()).decode()


def _secreto(**extra) -> dict:
    return {
        "host": "1.1.1.1",
        "port": "2222",
        "user": "deploy",
        "host_key": HOST_KEY,
        "private_key": _enc(LOCKED),
        "passphrase": _enc(PASSPHRASE),
    } | extra


def _no_scan(*_):
    raise AssertionError("a pinned key needs no scan")


@pytest.mark.parametrize("host", ["127.0.0.1", "10.1.2.3", "169.254.169.254", "localhost"])
def test_private_hosts_need_the_operator_allowlist(host, monkeypatch):
    with pytest.raises(SshRefused, match="host_not_allowed"):
        ssh_target.target_of(_secreto(host=host), _no_scan)
    monkeypatch.setattr(ssh_target, "OPERATOR_ALLOWLIST", frozenset({f"{host}:2222"}))
    assert ssh_target.target_of(_secreto(host=host), _no_scan).port == 2222


@pytest.mark.parametrize(
    "bad", [{"user": "-oProxyCommand=x"}, {"host": "-oProxyCommand=x"}, {"port": "22 -o"}]
)
def test_option_injection_is_refused(bad):
    with pytest.raises(SshRefused, match="settings_invalid"):
        ssh_target.target_of(_secreto(**bad), _no_scan)


def test_a_host_key_is_required():
    with pytest.raises(SshRefused, match="host_key_invalid"):
        ssh_target.target_of(_secreto(host_key=""), _no_scan)


def test_a_fingerprint_pin_takes_only_the_key_that_matches():
    other = HOST_KEY.replace(HOST_KEY.split()[1][-8:], "AAAAAAAA")
    pin = ssh_target.fingerprint(HOST_KEY)
    shown = ssh_target.target_of(_secreto(host_key=pin), lambda *_: [other, HOST_KEY])
    assert shown.host_key == HOST_KEY
    with pytest.raises(SshRefused, match="host_key_mismatch"):
        ssh_target.target_of(_secreto(host_key=pin), lambda *_: [other])


def test_files_are_private_pinned_and_unlocked(tmp_path):
    env = ssh_target.materialise(_secreto(), tmp_path, _no_scan)
    key_file, known_hosts = tmp_path / KEY_FILE, tmp_path / KNOWN_HOSTS
    for path in (key_file, known_hosts):
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert known_hosts.read_text() == f"[1.1.1.1]:2222 {HOST_KEY}\n"
    on_22 = ssh_target.materialise(_secreto(port="22"), tmp_path, _no_scan)
    assert Path(on_22["SLD_SSH_KNOWN_HOSTS"]).read_text() == f"1.1.1.1 {HOST_KEY}\n"
    serialization.load_ssh_private_key(key_file.read_bytes(), password=None)  # no passphrase
    assert env["SLD_SSH_HOST"] == env["TF_VAR_sld_ssh_host"] == "1.1.1.1"
    assert env["SLD_SSH_KEY_FILE"] == str(key_file) and env["SLD_SSH_PORT"] == "2222"
    assert "StrictHostKeyChecking=yes" in env["GIT_SSH_COMMAND"]
    assert not any("StrictHostKeyChecking=no" in value for value in env.values())
    ssh_target.forget(tmp_path)
    assert not key_file.exists() and not known_hosts.exists()


def test_a_wrong_passphrase_is_refused(tmp_path):
    with pytest.raises(SshRefused, match="private_key_invalid"):
        ssh_target.materialise(_secreto(passphrase=_enc("nope")), tmp_path, _no_scan)


def test_a_vps_run_gets_the_env_and_never_logs_the_key(params, caplog):
    caplog.set_level(logging.DEBUG)
    vps = params.model_copy(update={"stack_name": "vps_web", "secreto": _secreto()})
    before = dict(os.environ)
    credentials = job_credentials(vps)
    assert dict(os.environ) == before  # nothing stays in the worker
    assert Path(credentials["SLD_SSH_KEY_FILE"]).read_text().startswith("-----BEGIN OPENSSH")
    assert PASSPHRASE not in caplog.text and LOCKED.splitlines()[1] not in caplog.text
    run_dir.cleanup(vps.run_identity)


def test_the_key_files_are_gone_after_a_failed_action(params):
    vps = with_engine(params, "terraform").model_copy(
        update={"stack_name": "vps_web", "secreto": _secreto()}
    )
    seen = {}

    def failing(argv, **kwargs):
        seen["key"] = Path(kwargs["env"]["SLD_SSH_KEY_FILE"])
        return 1, ["boom"]

    result = runner.run_action(engine_for("terraform"), vps, "plan", Path("/x"), failing)
    assert result["rc"] == 1 and seen["key"].parent.is_dir() and not seen["key"].exists()
    run_dir.cleanup(vps.run_identity)


def test_a_job_container_gets_the_key_as_a_file(params):
    vps = params.model_copy(update={"stack_name": "vps_web", "secreto": _secreto()})
    document = job_document.job_document("pipeline Deploy", vps)
    assert b"SLD_SSH_KEY_FILE" in document and b"BEGIN OPENSSH" in document
    assert vps.secreto["private_key"].encode() not in document  # resolved, not forwarded


class FakeRun:
    def __init__(self, returncode=0, stderr=""):
        self.returncode, self.stderr, self.argv = returncode, stderr, []

    def __call__(self, argv, **kwargs):
        self.argv = argv
        self.folder = Path(argv[argv.index("-i") + 1]).parent
        return self


def test_the_check_runs_true_with_the_pinned_key_and_cleans_up():
    run = FakeRun()
    assert check_ssh(_secreto(), run, _no_scan) == {"status": "ready", "reason": None}
    assert run.argv[-3:] == ["--", "1.1.1.1", "true"]
    assert "StrictHostKeyChecking=yes" in run.argv and "-F" in run.argv
    assert not run.folder.exists()


@pytest.mark.parametrize(
    "stderr,reason",
    [
        ("Host key verification failed.", "host_key_mismatch"),
        ("deploy@1.1.1.1: Permission denied (publickey).", "access_denied"),
        ("connect to host 1.1.1.1 port 2222: Connection timed out", "unreachable"),
    ],
)
def test_check_failures_are_fixed_reasons(stderr, reason):
    assert check_ssh(_secreto(), FakeRun(255, stderr), _no_scan) == {
        "status": "no_access",
        "reason": reason,
    }


def test_a_private_host_is_refused_before_any_connection(monkeypatch):
    run = FakeRun()
    assert check_ssh(_secreto(host="10.0.0.1"), run, _no_scan)["reason"] == "host_not_allowed"
    assert run.argv == []


def _with_variables(params, **variables):
    secreto = _secreto(host="10.0.0.9") | {
        "extra_variables": {k: _enc(v) for k, v in variables.items()}
    }
    return params.model_copy(update={"stack_name": "vps_web", "secreto": secreto})


def test_a_tenant_variable_cannot_widen_the_allowlist(params, monkeypatch):
    tenant = _with_variables(
        params, SLD_SSH_HOST_ALLOWLIST="10.0.0.9", SLD_POWER_ENDPOINT_ALLOWLIST="x"
    )
    with pytest.raises(SshRefused, match="host_not_allowed"):
        job_credentials(tenant)
    run_dir.cleanup(tenant.run_identity)


def test_a_tenant_variable_cannot_move_the_key_or_known_hosts(params, monkeypatch):
    monkeypatch.setattr(ssh_target, "OPERATOR_ALLOWLIST", frozenset({"10.0.0.9"}))
    tenant = _with_variables(
        params,
        SLD_SSH_KEY_FILE="/tmp/evil",
        SLD_SSH_KNOWN_HOSTS="/dev/null",
        GIT_SSH_COMMAND="ssh -o StrictHostKeyChecking=no",
        TF_VAR_sld_ssh_host_key="ssh-ed25519 AAAA",
        SSH_AUTH_SOCK="/tmp/agent",
        ANSIBLE_TRANSPORT="local",
        ANSIBLE_SSH_EXECUTABLE="/tmp/evil",
        KEEP_ME="yes",
    )
    credentials = job_credentials(tenant)
    folder = run_dir.base_dir(tenant.run_identity)
    assert credentials["SLD_SSH_KEY_FILE"] == f"{folder}/{KEY_FILE}"
    assert credentials["SLD_SSH_KNOWN_HOSTS"] == f"{folder}/{KNOWN_HOSTS}"
    assert credentials["GIT_SSH_COMMAND"] == ssh_target.GIT_SSH_COMMAND
    assert credentials["TF_VAR_sld_ssh_host_key"] == HOST_KEY
    assert "SSH_AUTH_SOCK" not in credentials and credentials["KEEP_ME"] == "yes"
    assert not any(name.startswith("ANSIBLE_") for name in credentials)
    run_dir.cleanup(tenant.run_identity)


def test_a_custom_account_cannot_set_reserved_names(monkeypatch):
    from src.worker.security.providers_credentials import SecretsProviders

    monkeypatch.delenv("GIT_SSH_COMMAND", raising=False)
    SecretsProviders({"GIT_SSH_COMMAND": "evil", "FINE": "1"}).export()
    assert "GIT_SSH_COMMAND" not in os.environ and os.environ.pop("FINE") == "1"


@pytest.mark.parametrize(
    "bad", [{"user": "deploy\n"}, {"host": "1.1.1.1\n"}, {"host_key": HOST_KEY + "\n"}]
)
def test_a_trailing_newline_is_refused(bad):
    with pytest.raises(SshRefused):
        ssh_target.target_of(_secreto(**bad), _no_scan)
    with pytest.raises(SshRefused):
        ssh_target.pinned_key(ssh_target.fingerprint(HOST_KEY) + "\n", "1.1.1.1", 22, _no_scan)


def test_an_ansible_run_moves_only_to_the_accounts_targets():
    from src.worker.security.ssh_target import retargeted

    account = {
        "host": "vps.example.com",
        "port": "2222",
        "user": "deploy",
        "host_key": "a",
        "private_key": "k",
        "targets": "app.example.com,203.0.113.0/24",
    }
    moved = retargeted(account, {"target_host": "203.0.113.7", "target_host_key": "b", "x": 1})
    assert (moved["host"], moved["port"], moved["host_key"]) == ("203.0.113.7", "22", "b")
    assert moved["user"] == "deploy" and moved["private_key"] == "k"
    assert retargeted(account, {"target_host": "app.example.com", "target_host_key": "b"})
    assert retargeted(account, {"x": 1}) is account
    with pytest.raises(ssh_target.SshRefused, match="host_key_invalid"):
        retargeted(account, {"target_host": "203.0.113.7"})  # never trusted on first use
    for elsewhere in ("198.51.100.1", "evil.example.com"):
        with pytest.raises(ssh_target.SshRefused, match="target_not_allowed"):
            retargeted(account, {"target_host": elsewhere, "target_host_key": "b"})
    with pytest.raises(ssh_target.SshRefused, match="target_not_allowed"):
        retargeted(
            {**account, "targets": ""}, {"target_host": "203.0.113.7", "target_host_key": "b"}
        )
