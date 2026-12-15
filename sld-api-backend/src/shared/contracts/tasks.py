# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""API <-> worker contract.

The worker (sld-worker) is a separate service. The API does NOT import worker
code; it enqueues Celery tasks BY NAME and serializes the payload with the
duplicated DTOs below. These names and shapes MUST match the worker's task
declarations (see sld-worker CONTRACT.md / terraform_worker.py `name=`).
"""

from typing import Any

from pydantic import BaseModel


class TaskName:
    DEPLOY = "pipeline Deploy"
    DESTROY = "pipeline Destroy"
    PLAN = "pipeline Plan"
    DRIFT = "pipeline Drift"
    IMPORT = "pipeline Import"
    # Stop or start the deployment's supported resources; nothing is destroyed.
    POWER_OFF = "pipeline PowerOff"
    POWER_ON = "pipeline PowerOn"
    GIT_PULL = "pipeline git pull"
    # {"provider", "secreto"} -> {"status": "ready" | "no_access", "reason"}
    ACCOUNT_CHECK = "cloud account check"


class DeployParams(BaseModel):
    git_repo: str
    name: str
    stack_name: str
    environment: str
    squad: str
    branch: str
    iac_type: str
    version: str
    variables: dict[str, Any] | None = {}
    secreto: Any
    variables_file: str | None = ""
    project_path: str | None = ""
    user: str | None = ""
    task_id: str | None = ""
    # Optional git access token for private repos, resolved from a matching
    # github/gitlab integration. Empty for public repos (default behaviour).
    git_token: str | None = ""
    # Brownfield import: list of {"address": "<tf addr>", "id": "<real id>"}.
    import_blocks: list[dict[str, Any]] | None = []
    # Engine settings from the stack (terragrunt flags, pulumi backend...); the
    # worker validates them. Empty for terraform/tofu.
    engine_options: dict[str, Any] = {}
    # deployments.state_key; the worker uses it as the remote state key.
    state_key: str = ""
    # Tenant of the job (ids, stamped by deploy/infrastructure/job_payload.py).
    workspace_id: str = ""
    project_id: str = ""
    environment_id: str = ""
    cloud_account_id: str = ""
    # HMAC token that opens only this state key, until it expires (empty: shared token).
    state_token: str = ""
    # OPA bundle version the plan gate must find before apply (empty: no gate).
    policy_gate: str = ""
    # Power on only: capacities saved at power off, by resource address.
    power_restore: dict[str, Any] = {}
    # Plan cost estimator when it is not the built-in one: {url, workspace_id, api_key
    # (vault-encrypted)}. Empty: built-in price book.
    cost_estimator: dict[str, str] = {}

    @property
    def workspace_id_uuid(self):
        import uuid

        return uuid.UUID(self.workspace_id)


class DownloadGitRepoParams(BaseModel):
    git_repo: str
    name: str
    stack_name: str
    environment: str
    squad: str
    branch: str
    project_path: str
    # Access token for private repos (resolved from a matching git integration);
    # the worker injects it into the clone URL. Empty for public repos.
    git_token: str | None = ""
    # The engine decides how variables are discovered and validates its options.
    iac_type: str = "terraform"
    engine_options: dict[str, Any] = {}
    # The clone dir is namespaced by it in the worker (refused without it).
    workspace_id: str
