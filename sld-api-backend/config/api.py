# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import os

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Schedle config
    # API server  config
    API_V1_STR: str = "/api/v1"
    # Display/brand name (override with SLD_BRAND_NAME)
    BRAND_NAME: str = os.getenv("SLD_BRAND_NAME", "kiboUp Cloudstack AI")
    PROJECT_NAME: str = f"API {BRAND_NAME}"
    DESCRIPTION: str = """
    OpenSource solution that defines and manages the complete lifecycle of resources used and provisioned into a cloud
                    """
    VERSION: str = "1.0.0"
    AWS_PREFIX: list = ["aws"]
    GCLOUD_PREFIX: list = ["gcp"]
    AZURE_PREFIX: list = ["azure"]
    CUSTOM_PREFIX: list = ["custom"]
    VPS_PREFIX: list = ["vps"]  # servers over SSH (ssh cloud accounts)
    KUBE_PREFIX: list = ["k8s"]  # Kubernetes clusters (kubernetes cloud accounts)
    VSPHERE_PREFIX: list = ["vsphere", "vmware"]  # VMware vCenter (vsphere cloud accounts)
    PROVIDERS_SUPPORT: list = (
        AWS_PREFIX
        + GCLOUD_PREFIX
        + AZURE_PREFIX
        + CUSTOM_PREFIX
        + VPS_PREFIX
        + KUBE_PREFIX
        + VSPHERE_PREFIX
    )
    # NO insecure defaults for platform secrets — they are validated fail-closed
    # below (see _enforce_secure_config). Supply them via the environment / the
    # global .env (see play-with-sld/.env.example).
    PUBLIC_URL: str = os.getenv("SLD_SSO_WEB_URL", "")  # where people open the portal
    SECRET_KEY: str = os.getenv("SLD_SECRET_KEY", "")
    ALGORITHM: str = "HS256"
    # 60 minutes * 24 hours * 8 days = 8 days
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8
    _vault_env: str = os.getenv("SLD_SECRET_VAULT", "")
    SECRET_VAULT: bytes = _vault_env.encode() if _vault_env else b""
    PASSWORD_LEN: int = os.getenv("SLD_PASSWORD_LEN", 8)
    ROLLBACK: bool = os.getenv("SLD_ROLLBACK", False)
    DEPLOY_TMOUT: int = os.getenv("SLD_DEPLOY_TMOUT", 7200)
    GIT_TMOUT: int = os.getenv("SLD_GIT_TMOUT", 60)
    # SSH accounts may name a private or loopback host only when listed here
    # ("host" or "host:port"); empty by default: public hosts only.
    SSH_HOST_ALLOWLIST: list = [
        h.strip().lower() for h in os.getenv("SLD_SSH_HOST_ALLOWLIST", "").split(",") if h.strip()
    ]
    # Kubernetes API servers on private addresses the API may call (host or host:port),
    # comma separated; any other cluster must be on a public address.
    KUBE_API_ALLOWLIST: list = [
        h.strip().lower() for h in os.getenv("SLD_KUBE_API_ALLOWLIST", "").split(",") if h.strip()
    ]
    # Kafka brokers on private addresses a workspace may send events to (host or host:port),
    # comma separated, every broker of the cluster; any other must be public and use TLS.
    KAFKA_ALLOWLIST: list = [
        h.strip().lower() for h in os.getenv("SLD_KAFKA_ALLOWLIST", "").split(",") if h.strip()
    ]
    # vCenter hosts on private addresses an account may name (host), comma separated;
    # any other must be public. vCenters are usually private: list them here.
    VSPHERE_HOST_ALLOWLIST: list = [
        h.strip().lower()
        for h in os.getenv("SLD_VSPHERE_HOST_ALLOWLIST", "").split(",")
        if h.strip()
    ]
    # Model gateways (LiteLLM) on private addresses, or over plain http, a person may
    # connect the assistant to (host or host:port), comma separated; any other must be public.
    ASSISTANT_GATEWAY_ALLOWLIST: list = [
        h.strip().lower()
        for h in os.getenv("SLD_ASSISTANT_GATEWAY_ALLOWLIST", "").split(",")
        if h.strip()
    ]
    # git:// hosts the API may read refs and files from (stack form inference), comma
    # separated. Empty, the default, admits none: only https on allowed hosts is read.
    GIT_TRUSTED_HOSTS: list = [
        h.strip().lower() for h in os.getenv("SLD_GIT_TRUSTED_HOSTS", "").split(",") if h.strip()
    ]
    WORKER_TMOUT: int = os.getenv("SLD_WORKER_TMOUT", 300)
    ENV: str = os.getenv("SLD_ENV", "dev")
    DEBUG: bool = os.getenv("SLD_DEBUG", False)
    # Rollout phase 2 of the professional role keys: set it once every
    # replica runs a release that reads both the retired and today's keys.
    ROLE_KEYS_MIGRATE: bool = os.getenv("SLD_ROLE_KEYS_MIGRATE", "false").lower() == "true"
    BACKEND_USER: str = os.getenv("BACKEND_USER", "")
    BACKEND_PASSWD: str = os.getenv("BACKEND_PASSWD", "")
    BACKEND_SERVER: str = os.getenv("BACKEND_SERVER", "redis")
    CACHE_USER: str = os.getenv("SLD_CACHE_USER", "")
    CACHE_PASSWD: str = os.getenv("SLD_CACHE_PASSWD", "")
    CACHE_SERVER: str = os.getenv("SLD_CACHE_SERVER", "redis")
    # init user
    INIT_USER: dict = {
        "username": os.getenv("SLD_INIT_USER_NAME", "admin"),
        "fullname": os.getenv("SLD_INIT_USER_FULLNAME", "Master of the universe user"),
        "email": os.getenv("SLD_INIT_USER_email", "admin@example.com"),
    }
    AWS_CONFIG_DEFAULT_FOLDER: str = f"{os.environ['HOME']}/.aws"
    AWS_SHARED_CREDENTIALS_FILE: str = f"{AWS_CONFIG_DEFAULT_FOLDER}/credentials"
    AWS_SHARED_CONFIG_FILE: str = f"{AWS_CONFIG_DEFAULT_FOLDER}/config"
    TASK_MAX_RETRY: int = os.getenv("SLD_TASK_MAX_RETRY", 0)
    # The scan worker keeps task results in its own Redis, not in the platform's backend.
    SCAN_RESULTS_URL: str = os.getenv("SLD_SCAN_RESULTS_URL", "redis://redis/0")
    # false in the light edition: no scan worker listens, so scans are refused, not queued.
    SCAN_WORKER: bool = os.getenv("SLD_SCAN_WORKER", "true").lower() == "true"
    TASK_RETRY_INTERVAL: int = os.getenv("SLD_TASK_RETRY_INTERVAL", 20)
    TASK_LOCKED_EXPIRED: int = os.getenv("SLD_TASK_LOCKED_EXPIRED", 300)
    TASK_ROUTE: bool = os.getenv("SLD_TASK_ROUTE", False)
    TERRAFORM_BIN_REPO: str = os.getenv(
        "SLD_TERRAFORM_BIN_REPO", "https://releases.hashicorp.com/terraform"
    )
    REMOTE_STATE: str = os.getenv("SLD_REMOTE_STATE", "http://remote-state:8080")
    # Per-job remote-state tokens (HMAC); shared with sld-remote-state, never the worker.
    STATE_TOKEN_KEY: str = os.getenv("SLD_STATE_TOKEN_KEY", "")
    # Must outlive the longest job (queue wait + run + the final unlock).
    STATE_TOKEN_TTL: int = int(os.getenv("SLD_STATE_TOKEN_TTL", "43200"))
    # Multi-tenant SaaS: refuses the shared runner and global agent credentials.
    SAAS_MODE: bool = os.getenv("SLD_SAAS_MODE", "false").lower() == "true"


settings = Settings()


# --- Fail-closed: refuse to start with missing/known-insecure platform secrets.
# These previously shipped as committed defaults; running with them = full
# compromise. We reject empties, the old public defaults, and weak lengths.
_OLD_SECRET_KEY = "09d25e094faa6ca2556c818166b7a9563b93f7099f6f0f4caa6cf63b88e8d3e7"  # gitleaks:allow (the old public default, refused below)
_OLD_VAULT = b"h0aW9hCz_wmEplvlFdoWjqx2pund1gGlcoZ2eqvYpCM="


def _enforce_secure_config() -> None:
    problems = []
    if (
        not settings.SECRET_KEY
        or settings.SECRET_KEY == _OLD_SECRET_KEY
        or len(settings.SECRET_KEY) < 32
    ):
        problems.append(
            "SLD_SECRET_KEY must be set to a unique random value of >=32 chars "
            "(the old committed default is rejected)."
        )
    if not settings.SECRET_VAULT or settings.SECRET_VAULT == _OLD_VAULT:
        problems.append(
            "SLD_SECRET_VAULT must be set to a unique Fernet key "
            '(generate: python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())").'
        )
    if problems:
        raise RuntimeError(
            "Refusing to start — insecure configuration detected:\n  - "
            + "\n  - ".join(problems)
            + "\nSee play-with-sld/.env.example."
        )


_enforce_secure_config()
