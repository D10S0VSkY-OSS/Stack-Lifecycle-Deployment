# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Terraform and OpenTofu: same CLI, different binary."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.worker.cost import estimate_from_plan_file, plan_json_of
from src.worker.domain.entities.worker import DeployParams, RepoParams
from src.worker.domain.interfaces.engine import Argv, Workspace
from src.worker.providers.hashicorp import download
from src.worker.providers.hashicorp.aws_endpoints import write_endpoints
from src.worker.providers.hashicorp.provider_pins import options_of, write_pins
from src.worker.providers.hashicorp.templates import read_variables, write_backend, write_tfvars

TERRAFORM_ACTIONS = frozenset({"plan", "apply", "destroy", "drift", "import"})
# `init` alone: the apply step of a gated container deploy (runners/gated_deploy.py).
SAVED_PLAN_ACTIONS = TERRAFORM_ACTIONS | {"init"}


INIT_ARGS = ["init", "-no-color", "-input=false", "--upgrade"]


@dataclass(frozen=True)
class HashicorpEngine:
    name: str
    actions: frozenset[str] = SAVED_PLAN_ACTIONS

    def validate_options(self, options: dict[str, Any]) -> None:
        options_of(options)  # EngineOptionsError: only `provider_versions` is known

    def install(self, params: DeployParams) -> Path:
        return download.install(self.name, params.version)

    def write_state_config(self, params: DeployParams, workspace: Workspace) -> None:
        write_backend(params, workspace)

    def write_variables(self, params: DeployParams, workspace: Workspace) -> None:
        """What SLD adds to the config besides the backend: tfvars and provider pins."""
        write_tfvars(params, workspace)
        write_pins(params.engine_options, workspace)

    def extra_env(self, params: DeployParams, workspace: Workspace) -> dict[str, str]:
        return {}

    def write_endpoints(self, workspace: Workspace, credentials: dict[str, str]) -> None:
        """aws < 5 ignores AWS_ENDPOINT_URL: an operator-allowed one goes in an override."""
        write_endpoints(workspace, credentials, self.name)

    def commands(self, action: str, params: DeployParams, workspace: Workspace) -> list[Argv]:
        tool = str(workspace.binaries / self.name)
        var_file = f"-var-file={params.vars_file}"
        init = [tool, *INIT_ARGS]
        by_action = {
            # Apply step of a gated container deploy: no --upgrade, the plan's locks.
            "init": [[tool, "init", "-no-color", "-input=false"]],
            "plan": [init, [tool, "plan", "-input=false", "-refresh", "-no-color", var_file,
                            f"-out={params.name}.tfplan"]],
            "apply": [[tool, "apply", "-input=false", "-auto-approve", "-no-color",
                       f"{params.name}.tfplan"]],
            "destroy": [init, [tool, "destroy", "-input=false", "-auto-approve", "-no-color",
                               var_file]],
            # Drift: refresh-plan with -detailed-exitcode: 0 in sync, 2 drift, 1 error.
            "drift": [init, [tool, "plan", "-input=false", "-refresh", "-no-color",
                             "-detailed-exitcode", var_file]],
            # Brownfield import: writes HCL for the import {} blocks; NO apply here.
            "import": [init, [tool, "plan", "-input=false", "-no-color", var_file,
                              "-generate-config-out=generated.tf"]],
        }  # fmt: skip
        return by_action[action]

    def discover_variables(self, params: RepoParams, workspace: Workspace) -> dict[str, Any]:
        return read_variables(workspace.path)

    def outputs(self, params: DeployParams, workspace: Workspace, env: dict[str, str]) -> None:
        return None  # the API reads them from the terraform state

    def plan_json(self, params: DeployParams, workspace: Workspace) -> dict | None:
        """`show -json` of the saved plan that apply will use; None if it cannot be read."""
        tool = str(workspace.binaries / self.name)
        return plan_json_of(tool, f"{params.name}.tfplan", cwd=str(workspace.path))

    def estimate_cost(self, params: DeployParams, workspace: Workspace) -> dict[str, Any] | None:
        tool = str(workspace.binaries / self.name)
        return estimate_from_plan_file(tool, f"{params.name}.tfplan", cwd=str(workspace.path))

    def estimate_inputs(self, params: DeployParams, workspace: Workspace) -> list[dict[str, Any]]:
        return terraform_plans(params.name, self.plan_json(params, workspace))


def terraform_plans(project: str, plan: dict | None) -> list[dict[str, Any]]:
    return [{"format": "terraform-plan", "project": project, "plan": plan}] if plan else []
