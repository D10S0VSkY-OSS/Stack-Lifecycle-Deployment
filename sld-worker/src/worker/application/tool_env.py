# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The environment an IaC tool gets: an allowlist of the worker env plus the job's
own credentials. Tools run user-controlled code (external data sources,
local-exec, Pulumi programs, CDK apps), so no other worker secret may reach them."""

import os

from config.api import settings
from src.worker.domain.entities.worker import DeployParams
from src.worker.security.providers_credentials import secret
from src.worker.security.ssh_target import retargeted

WORKER_ENV_ALLOWLIST = frozenset(
    {
        "PATH", "HOME", "USER", "LANG", "LC_ALL", "TZ", "TMPDIR",
        "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy",
        "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "NODE_EXTRA_CA_CERTS",
        "TF_PLUGIN_CACHE_DIR", "TF_CLI_CONFIG_FILE", "NPM_CONFIG_CACHE", "npm_config_cache",
    }
)  # fmt: skip
# The pod's web identity (EKS IRSA): only use_irsa accounts run as it.
POD_IDENTITY = ("AWS_ROLE_ARN", "AWS_WEB_IDENTITY_TOKEN_FILE", "AWS_STS_REGIONAL_ENDPOINTS")
# A job container gets its credentials already resolved by the dispatcher (on stdin):
# it never holds the vault key that decrypts `secreto` (runners/job_main.py sets it).
PRESET: dict[str, str] | None = None


def job_credentials(params: DeployParams) -> dict[str, str]:
    """What secret() exports for this job (cloud keys, extra and custom variables).
    os.environ is restored right after, so nothing outlives the job in the worker."""
    if PRESET is not None:
        return dict(PRESET)
    before = dict(os.environ)
    try:
        secret(
            params.stack_name,
            params.environment,
            params.squad,
            params.name,
            _target(params),
            run_identity=params.run_identity,
        )
        return {k: v for k, v in os.environ.items() if before.get(k) != v}
    finally:
        os.environ.clear()
        os.environ.update(before)


def _target(params: DeployParams):
    """An Ansible run may move its SSH account to the host its variables name."""
    if params.iac_type != "ansible":
        return params.secreto
    return retargeted(params.secreto, params.variables)


def uses_pod_identity(params: DeployParams, credentials: dict[str, str]) -> bool:
    """Only an account that says use_irsa (allowed per workspace by the API)."""
    is_aws = any(prefix in params.stack_name.lower() for prefix in settings.AWS_PREFIX)
    secreto = params.secreto if isinstance(params.secreto, dict) else {}
    irsa = bool(secreto.get("use_irsa"))
    return is_aws and irsa and "AWS_ACCESS_KEY_ID" not in credentials


def tool_env(params: DeployParams, credentials: dict[str, str]) -> dict[str, str]:
    worker = os.environ
    env = {k: v for k, v in worker.items() if k in WORKER_ENV_ALLOWLIST}
    if uses_pod_identity(params, credentials):
        env |= {k: worker[k] for k in POD_IDENTITY if k in worker}
    return env | credentials
