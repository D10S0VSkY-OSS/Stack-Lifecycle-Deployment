# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What a task receives. One typed object is built once and handed to every step."""

from typing import Any

from pydantic import BaseModel, model_validator


class RepoParams(BaseModel):
    """Enough to clone a stack and inspect it (the `pipeline git pull` task)."""

    git_repo: str
    name: str
    stack_name: str
    environment: str
    squad: str
    branch: str
    project_path: str | None = ""
    # Optional git access token for private-repo cloning (resolved by the API
    # from a matching github/gitlab integration); empty for public repos.
    git_token: str | None = ""
    iac_type: str = "terraform"
    # The job's tenant (ids, stamped by the API). Run dir, lock and default stack names
    # are built from it, so equal names in two workspaces never share any of them.
    workspace_id: str = ""
    project_id: str = ""
    environment_id: str = ""
    cloud_account_id: str = ""
    # Opens only state_key on sld-remote-state; empty: the worker's shared token (legacy).
    state_token: str = ""
    # OPA bundle version the plan gate must find before apply (empty: no gate).
    policy_gate: str = ""
    # Engine-specific settings (terragrunt flags, pulumi backend...). Each engine
    # validates its own; terraform and tofu take only `provider_versions`.
    engine_options: dict[str, Any] = {}
    # Key of the deployment in the SLD remote state, stored by the API per deployment.
    # Empty only in payloads from an API older than multi-tenancy: then the old formula.
    state_key: str = ""

    @model_validator(mode="after")
    def _legacy_state_key(self) -> RepoParams:
        if not self.state_key:
            self.state_key = f"{self.stack_name}-{self.squad}-{self.environment}-{self.name}"
        return self

    @model_validator(mode="after")
    def _tenant_required(self) -> RepoParams:
        # No silent default workspace.
        if not self.workspace_id:
            raise ValueError("payload without workspace_id refused")
        return self

    @property
    def run_identity(self) -> str:
        """Unique per deployment and workspace: run dir and namespaced stack names."""
        return f"{self.workspace_id}:{self.state_key}"

    @property
    def lock_key(self) -> str:
        """Same key the API takes before enqueueing (deploy lock, Redis db 2)."""
        return f"lock:{self.workspace_id}:{self.state_key}"


class DownloadGitRepoParams(RepoParams):
    pass


class DeployParams(RepoParams):
    iac_type: str
    version: str
    variables: dict[str, Any] | None = {}
    secreto: Any
    variables_file: str | None = ""
    user: str | None = ""
    task_id: str | None = ""
    # Brownfield import: list of {"address": "<tf addr>", "id": "<real id>"}.
    # Written as import {} blocks into the run dir before `plan -generate-config-out`.
    import_blocks: list[dict[str, Any]] | None = []
    # Power on only: capacities saved at power off, by resource address.
    power_restore: dict[str, Any] = {}
    # Coin's {url, workspace_id, api_key (vault-encrypted)}; empty: built-in price book.
    cost_estimator: dict[str, str] = {}

    @property
    def vars_file(self) -> str:
        return self.variables_file or f"{self.name}.tfvars.json"


def namespaced(params: RepoParams) -> str:
    """The default name of things the job creates in the cloud (Pulumi stack, CFN stack):
    the state key of deployments made since multi-tenancy (`ws-…--…`, unique per
    workspace). Older ones keep their name-built default, or their stack would change."""
    return params.state_key if params.state_key.startswith("ws-") else ""
