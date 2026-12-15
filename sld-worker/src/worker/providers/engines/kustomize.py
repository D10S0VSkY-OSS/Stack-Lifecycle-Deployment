# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A kustomization (or plain manifests) from the stack's repository, applied to the
account's cluster with kubectl's built-in kustomize.

`plan` is a server-side dry run, `apply` a server-side apply as field manager `sld`
(a conflict with another manager fails, it is never forced), `destroy` deletes what
the kustomization renders. Generators that run programs (exec plugins, helmCharts)
stay off: their flags are never passed. Kustomizations take no deploy variables.
"""

from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from src.worker.domain.entities.worker import DeployParams, RepoParams
from src.worker.domain.interfaces.engine import Argv, EngineOptionsError, Workspace
from src.worker.providers.engines.helm import image_tool, inside

ACTIONS = frozenset({"plan", "apply", "destroy"})
SERVER_SIDE = ["--server-side", "--field-manager=sld"]


class KustomizeOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str = "."

    @field_validator("path")
    @classmethod
    def _path(cls, path: str) -> str:
        return inside(path)


def parse_options(raw: dict[str, Any]) -> KustomizeOptions:
    try:
        return KustomizeOptions(**raw)
    except ValidationError as err:
        raise EngineOptionsError(f"Invalid kustomize options: {err}") from err


class KustomizeEngine:
    name = "kustomize"
    actions = ACTIONS

    def validate_options(self, options: dict[str, Any]) -> None:
        parse_options(options)

    def install(self, params: DeployParams) -> Path:
        return image_tool("kubectl")

    def write_state_config(self, params: DeployParams, workspace: Workspace) -> None:
        """The cluster is the state."""

    def write_variables(self, params: DeployParams, workspace: Workspace) -> None:
        if params.variables:
            raise EngineOptionsError("kustomize takes no variables: put them in the kustomization")

    def extra_env(self, params: DeployParams, workspace: Workspace) -> dict[str, str]:
        return {"KUBECACHEDIR": str(workspace.run_root / ".kube-cache")}

    def commands(self, action: str, params: DeployParams, workspace: Workspace) -> list[Argv]:
        kubectl, path = (
            str(workspace.binaries / "kubectl"),
            parse_options(params.engine_options).path,
        )
        by_action = {
            "plan": [kubectl, "apply", "-k", path, *SERVER_SIDE, "--dry-run=server"],
            "apply": [kubectl, "apply", "-k", path, *SERVER_SIDE],
            "destroy": [kubectl, "delete", "-k", path, "--ignore-not-found", "--wait"],
        }
        return [by_action[action]]

    def discover_variables(self, params: RepoParams, workspace: Workspace) -> dict[str, Any]:
        return {"variable": {}}

    def outputs(
        self, params: DeployParams, workspace: Workspace, env: dict[str, str]
    ) -> dict[str, Any]:
        return {}

    def estimate_cost(self, params: DeployParams, workspace: Workspace) -> None:
        return None

    def estimate_inputs(self, params: DeployParams, workspace: Workspace) -> list[dict[str, Any]]:
        return []
