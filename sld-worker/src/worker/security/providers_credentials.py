# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import ast
import configparser
import json
import logging
import os
import re
from pathlib import Path

import boto3

from config.api import settings
from src.shared.security.vault import vault_decrypt

log = logging.getLogger(__name__)


# Cloud credential env vars set by secret(). The pipeline snapshots them for the
# subprocess, then scrubs them from the live process env so the next task in this
# shared worker can't inherit another tenant's credentials.
CLOUD_CRED_ENV = (
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_DEFAULT_REGION",
    "AWS_SESSION_TOKEN",
    "TF_VAR_role_arn",
    "GOOGLE_CLOUD_KEYFILE_JSON",
    "ARM_CLIENT_ID",
    "ARM_CLIENT_SECRET",
    "ARM_SUBSCRIPTION_ID",
    "ARM_TENANT_ID",
)


def scrub_cloud_creds() -> None:
    for key in CLOUD_CRED_ENV:
        os.environ.pop(key, None)


def _mask(value) -> str:
    """Safe-to-log view of a sensitive string: a short prefix + length, never the
    full value. Used for things like an AWS access key id (so you can confirm it
    decrypted to a real 'AKIA…' value) without leaking it."""
    if not value:
        return "<empty>"
    s = str(value)
    return f"{s[:4]}…(len={len(s)})"


def _secreto_summary(secreto) -> str:
    """Describe the credential payload WITHOUT revealing secret values: its type,
    its keys, and which expected fields are present/non-empty + their (encrypted)
    lengths. This is the key diagnostic for 'creds not reaching the worker'."""
    if not isinstance(secreto, dict):
        return f"<not a dict: type={type(secreto).__name__} value={'set' if secreto else 'empty/None'}>"
    fields = (
        "access_key_id",
        "secret_access_key",
        "default_region",
        "role_arn",
        "profile_name",
        "source_profile",
        "client_id",
        "client_secret",
        "subscription_id",
        "tenant_id",
        "gcloud_keyfile_json",
    )
    present = {
        k: (f"len={len(str(secreto[k]))}" if secreto.get(k) else "MISSING/empty")
        for k in fields
        if k in secreto
    }
    return f"keys={list(secreto.keys())} | present={present}"


@vault_decrypt
def decrypt(secreto):
    try:
        return secreto
    except Exception as err:
        raise err


# Names a tenant's variables may not set: SLD's own SSH target and files, the SSH and
# git-over-SSH options, Ansible's settings (ANSIBLE_TRANSPORT=local would run a play on
# the worker), the Terragrunt endpoint shim and any operator allowlist.
# KUBE/HELM_: KUBECONFIG and the tools' own settings point at the account's cluster.
RESERVED_PREFIXES = (
    "SLD_SSH_", "GIT_SSH", "SSH_", "TF_VAR_SLD_SSH_", "SLD_SHIM_", "ANSIBLE_", "KUBE", "HELM_",
    # The worker's own clients read these: where AWS, git and HTTP go, and whom they trust.
    "AWS_ENDPOINT_URL", "AWS_ROLE_", "AWS_WEB_IDENTITY", "AWS_CONFIG_FILE", "AWS_CA_BUNDLE",
    "AWS_SHARED_CREDENTIALS_FILE", "AWS_IGNORE_CONFIGURED", "BOTO_", "GIT_",
    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "REQUESTS_CA_BUNDLE",
    "CURL_CA_BUNDLE", "SSL_CERT_", "PYTHON", "LD_",
)  # fmt: skip
RESERVED_NAME = re.compile(r"SLD_[A-Z0-9_]*ALLOWLIST")


def tenant_may_set(name: str) -> bool:
    reserved = name.upper().startswith(RESERVED_PREFIXES) or RESERVED_NAME.fullmatch(name.upper())
    if reserved:
        log.warning("[creds] account variable %s is reserved for SLD: dropped", name[:80])
    return not reserved


def export_environment_variables(dictionary):
    if "extra_variables" in dictionary and isinstance(dictionary["extra_variables"], dict):
        for key, value in dictionary["extra_variables"].items():
            if tenant_may_set(key):
                os.environ[key] = decrypt(value)


class SecretsProviders:
    def __init__(self, secret_provider: dict) -> None:
        self.secret_provider = secret_provider

    def export(self):
        for k, v in self.secret_provider.items():
            if tenant_may_set(k):
                os.environ[k] = v


def _irsa_available() -> bool:
    """True when the pod runs with an IRSA web-identity role (EKS injects these)."""
    return bool(os.getenv("AWS_ROLE_ARN") and os.getenv("AWS_WEB_IDENTITY_TOKEN_FILE"))


def assume_role_args(secreto: dict, session_name: str) -> dict:
    """The tenant's role with the ExternalId SLD bound to its workspace (when sent)."""
    args = {"RoleArn": secreto["role_arn"], "RoleSessionName": session_name[:64]}
    if secreto.get("external_id"):
        args["ExternalId"] = secreto["external_id"]
    return args


def _keyless_credentials(secreto: dict, session_name: str) -> None:
    """Keyless account: SLD signed a token for this run; AWS trusts SLD's issuer and
    hands back temporary keys for the account's role. No key is ever stored."""
    try:
        sts = boto3.client("sts", region_name=secreto.get("default_region") or "us-east-1")
        found = sts.assume_role_with_web_identity(
            RoleArn=secreto["role_arn"],
            RoleSessionName=session_name[:64],
            WebIdentityToken=secreto["web_identity_token"],
        )["Credentials"]
        os.environ["AWS_ACCESS_KEY_ID"] = found["AccessKeyId"]
        os.environ["AWS_SECRET_ACCESS_KEY"] = found["SecretAccessKey"]
        os.environ["AWS_SESSION_TOKEN"] = found["SessionToken"]
        if secreto.get("default_region"):
            os.environ["AWS_DEFAULT_REGION"] = secreto["default_region"]
        os.environ["TF_VAR_role_arn"] = secreto["role_arn"]
        log.info("[creds][aws] keyless role %s assumed", secreto["role_arn"])
    except Exception as err:
        log.exception("[creds][aws] FAILED keyless path (%s): %s", type(err).__name__, err)


def aws_credentials_context(secreto: dict, session_name: str = "sld-worker"):
    log.info(
        "[creds][aws] injecting AWS credentials | session=%s | %s",
        session_name,
        _secreto_summary(secreto),
    )
    secreto = secreto or {}
    region = secreto.get("default_region")
    has_static = bool(secreto.get("access_key_id") and secreto.get("secret_access_key"))

    if secreto.get("web_identity_token"):
        _keyless_credentials(secreto, session_name)
        return

    # IRSA path, only for accounts that say use_irsa (the API allows them per
    # workspace): the pod's web identity, with the squad role_arn assumed on top. An
    # account with no keys and no use_irsa gets nothing: never the worker's own identity.
    if secreto.get("use_irsa") and _irsa_available():
        try:
            if region:
                os.environ["AWS_DEFAULT_REGION"] = region
            role_arn = secreto.get("role_arn")
            if role_arn:
                log.info(
                    "[creds][aws] IRSA → assuming squad role %s (session=%s)",
                    role_arn,
                    session_name,
                )
                sts_client = boto3.client("sts")  # picks up the pod's web identity
                assumed_role = sts_client.assume_role(**assume_role_args(secreto, session_name))
                credentials = assumed_role["Credentials"]
                # Static temp creds override the web identity for terraform/boto3.
                os.environ["AWS_ACCESS_KEY_ID"] = credentials["AccessKeyId"]
                os.environ["AWS_SECRET_ACCESS_KEY"] = credentials["SecretAccessKey"]
                os.environ["AWS_SESSION_TOKEN"] = credentials["SessionToken"]
                if region:
                    os.environ["AWS_DEFAULT_REGION"] = region
                os.environ["TF_VAR_role_arn"] = role_arn
                log.info(
                    "[creds][aws] IRSA assume_role OK | temp AWS_ACCESS_KEY_ID=%s | expires=%s",
                    _mask(credentials["AccessKeyId"]),
                    credentials.get("Expiration"),
                )
            else:
                # No squad role → terraform/boto3 use the pod's web identity directly.
                log.info("[creds][aws] using IRSA pod role (no squad assume_role)")
        except Exception as err:
            log.exception("[creds][aws] FAILED IRSA path (%s): %s", type(err).__name__, err)
        return

    if not has_static:
        log.error("[creds][aws] account has no keys and is not IRSA: no credentials set")
        return

    # Static-keys path (legacy, unchanged): decrypt the account keys, optional assume_role.
    try:
        access_key = decrypt(secreto.get("access_key_id"))
        secret_key = decrypt(secreto.get("secret_access_key"))
        os.environ["AWS_ACCESS_KEY_ID"] = access_key
        os.environ["AWS_SECRET_ACCESS_KEY"] = secret_key
        os.environ["AWS_DEFAULT_REGION"] = secreto.get("default_region")
        log.info(
            "[creds][aws] base credentials decrypted + set | AWS_ACCESS_KEY_ID=%s | "
            "AWS_SECRET_ACCESS_KEY=set(len=%s) | AWS_DEFAULT_REGION=%s | role_arn=%s",
            _mask(access_key),
            len(secret_key or ""),
            secreto.get("default_region") or "<none>",
            secreto.get("role_arn") or "<none>",
        )

        if secreto.get("role_arn"):
            log.info(
                "[creds][aws] assuming role %s (session=%s)", secreto.get("role_arn"), session_name
            )
            sts_client = boto3.client(
                "sts",
                aws_access_key_id=access_key,
                aws_secret_access_key=secret_key,
            )
            assumed_role = sts_client.assume_role(**assume_role_args(secreto, session_name))
            credentials = assumed_role["Credentials"]
            os.environ["AWS_ACCESS_KEY_ID"] = credentials["AccessKeyId"]
            os.environ["AWS_SECRET_ACCESS_KEY"] = credentials["SecretAccessKey"]
            os.environ["AWS_DEFAULT_REGION"] = secreto.get("default_region")
            os.environ["AWS_SESSION_TOKEN"] = credentials["SessionToken"]
            os.environ["TF_VAR_role_arn"] = secreto.get("role_arn")
            log.info(
                "[creds][aws] assume_role OK | temp AWS_ACCESS_KEY_ID=%s | session token set | expires=%s",
                _mask(credentials["AccessKeyId"]),
                credentials.get("Expiration"),
            )
    except Exception as err:
        # This is the prime suspect for "creds not reaching the worker": empty
        # secreto (no matching cloud account for this env/squad), a vault-key
        # mismatch between API and worker (decrypt fails), or an STS denial.
        log.exception(
            "[creds][aws] FAILED to inject AWS credentials (%s): %s", type(err).__name__, err
        )


def createLocalFolder(dir_path: str):
    try:
        os.makedirs(dir_path)
    except FileExistsError:
        pass
    except Exception:
        raise


def vsphere_environment(secreto: dict) -> dict[str, str]:
    """What the vsphere providers of Terraform and Pulumi read; the datacenter as a
    variable a stack may declare (sld_vsphere_datacenter)."""
    unverified = "true" if secreto.get("use_unverified_ssl") else "false"
    return {
        "VSPHERE_SERVER": str(secreto["vcenter"]),
        "VSPHERE_USER": decrypt(secreto["user"]),
        "VSPHERE_PASSWORD": decrypt(secreto["password"]),
        "VSPHERE_ALLOW_UNVERIFIED_SSL": unverified,
        "TF_VAR_sld_vsphere_datacenter": str(secreto.get("datacenter") or ""),
    }


def secret(
    stack_name,
    environment,
    squad,
    name,
    secreto,
    run_identity="",
):
    sl = (stack_name or "").lower()
    log.info(
        "[creds] secret() resolving provider | stack=%s | env=%s | squad=%s | name=%s | %s",
        stack_name,
        environment,
        squad,
        name,
        _secreto_summary(secreto),
    )
    if any(i in sl for i in settings.AWS_PREFIX):
        log.info("[creds] provider matched = AWS (prefix in stack name)")
        session_name = f"{squad}-{environment}-{name}"
        export_environment_variables(secreto)  # account extra variables, as for GCP/Azure
        aws_credentials_context(secreto=secreto, session_name=session_name)

    elif any(i in sl for i in settings.GCLOUD_PREFIX):
        log.info("[creds] provider matched = GCP")
        export_environment_variables(secreto)
        from src.worker.tasks.helpers.run_dir import base_dir

        gcloud_keyfile = f"{base_dir(run_identity)}/gcp_{environment}_{stack_name}_{name}.json"
        gcloud_keyfile_data = ast.literal_eval(decrypt(secreto.get("gcloud_keyfile_json")))
        # Create the keyfile owner-only (0600) BEFORE writing the secret into it,
        # so it's never briefly world-readable on a shared worker.
        fd = os.open(gcloud_keyfile, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as gcloud_file:
            json.dump(gcloud_keyfile_data, gcloud_file, indent=4)

        os.environ["GOOGLE_CLOUD_KEYFILE_JSON"] = gcloud_keyfile
        # The key names its project: stacks need not repeat it (an account variable wins).
        if gcloud_keyfile_data.get("project_id") and not os.environ.get("GOOGLE_PROJECT"):
            os.environ["GOOGLE_PROJECT"] = str(gcloud_keyfile_data["project_id"])

    elif any(i in sl for i in settings.AZURE_PREFIX):
        log.info("[creds] provider matched = Azure")
        export_environment_variables(secreto)
        os.environ["ARM_CLIENT_ID"] = decrypt(secreto.get("client_id"))
        os.environ["ARM_CLIENT_SECRET"] = decrypt(secreto.get("client_secret"))
        os.environ["ARM_SUBSCRIPTION_ID"] = secreto.get("subscription_id")
        os.environ["ARM_TENANT_ID"] = secreto.get("tenant_id")

    elif any(i in sl for i in settings.CUSTOM_PREFIX):
        log.info("[creds] provider matched = Custom")
        configuration = ast.literal_eval(secreto.get("custom_provider_keyfile_json"))
        R = SecretsProviders(configuration)
        R.export()

    elif any(i in sl for i in settings.VPS_PREFIX):
        log.info("[creds] provider matched = VPS (ssh)")
        from src.worker.security.ssh_target import materialise
        from src.worker.tasks.helpers.run_dir import base_dir

        # The target first, from the worker's own environment; tenant variables after,
        # and none of them may touch a reserved SLD_SSH_* or SSH name.
        target = materialise(secreto, Path(base_dir(run_identity)))
        export_environment_variables(secreto)
        os.environ.update(target)

    elif any(i in sl for i in settings.KUBE_PREFIX):
        log.info("[creds] provider matched = Kubernetes")
        from src.worker.security.kube_target import materialise as kubeconfig_for
        from src.worker.tasks.helpers.run_dir import base_dir

        target = kubeconfig_for(secreto, Path(base_dir(run_identity)))
        export_environment_variables(secreto)
        os.environ.update(target)

    elif any(i in sl for i in settings.VSPHERE_PREFIX):
        log.info("[creds] provider matched = VMware vSphere")
        export_environment_variables(secreto)
        os.environ.update(vsphere_environment(secreto))

    else:
        # No provider prefix matched the stack name → NO cloud credentials are
        # injected at all. A very common cause of "creds not reaching the worker"
        # (e.g. the stack name doesn't contain 'aws'). Surface it loudly.
        log.warning(
            "[creds] NO provider matched for stack=%s — NO cloud credentials injected! "
            "AWS_PREFIX=%s GCLOUD_PREFIX=%s AZURE_PREFIX=%s CUSTOM_PREFIX=%s",
            stack_name,
            settings.AWS_PREFIX,
            settings.GCLOUD_PREFIX,
            settings.AZURE_PREFIX,
            settings.CUSTOM_PREFIX,
        )


def unsecret(stack_name, environment, squad, name, secreto):
    if any(i in stack_name.lower() for i in settings.AWS_PREFIX):
        try:
            if secreto.get("profile_name"):
                config = configparser.ConfigParser(strict=False)
                config.read(settings.AWS_SHARED_CONFIG_FILE)
                profile_name = secreto.get("profile_name")
                config.remove_option(f"profile {profile_name}", "role_arn")
                config.remove_option(f"profile {profile_name}", "region")
                config.remove_option(f"profile {profile_name}", "source_profile")
                config.remove_section(f"profile {profile_name}")
                with open(settings.AWS_SHARED_CONFIG_FILE, "w") as configfile:
                    config.write(configfile)
                logging.info("removed config done")
                del config

            if secreto.get("source_profile"):
                config = configparser.ConfigParser(strict=False)
                config.read(settings.AWS_SHARED_CREDENTIALS_FILE)
                source_profile = secreto.get("source_profile")
                config.remove_option(source_profile, "region")
                config.remove_option(source_profile, "aws_access_key_id")
                config.remove_option(source_profile, "aws_secret_access_key")
                config.remove_section(source_profile)
                with open(settings.AWS_SHARED_CREDENTIALS_FILE, "w") as credentialsfile:
                    config.write(credentialsfile)
                logging.info("removed credentials done")
                del config
            else:
                # pop(.., None) so a missing key (e.g. a prior task that crashed
                # before unsecret) never aborts the cleanup and leaks creds to the
                # next task in this shared worker process.
                os.environ.pop("AWS_ACCESS_KEY_ID", None)
                os.environ.pop("AWS_SECRET_ACCESS_KEY", None)
                os.environ.pop("AWS_DEFAULT_REGION", None)
                os.environ.pop("AWS_SESSION_TOKEN", None)
                os.environ.pop("TF_VAR_role_arn", None)
        except Exception as err:
            logging.warning(err)
    elif any(i in stack_name.lower() for i in settings.GCLOUD_PREFIX):
        keyfile = os.environ.pop("GOOGLE_CLOUD_KEYFILE_JSON", None)
        os.environ.pop("GOOGLE_PROJECT", None)
        if keyfile:
            try:
                os.remove(keyfile)  # don't leave the GCP keyfile on disk
            except OSError:
                pass
    elif any(i in stack_name.lower() for i in settings.AZURE_PREFIX):
        os.environ.pop("ARM_CLIENT_ID", None)
        os.environ.pop("ARM_CLIENT_SECRET", None)
        os.environ.pop("ARM_SUBSCRIPTION_ID", None)
        os.environ.pop("ARM_TENANT_ID", None)

    elif any(i in stack_name.lower() for i in settings.CUSTOM_PREFIX):
        pass
