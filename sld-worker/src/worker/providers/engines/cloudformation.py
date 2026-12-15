# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""AWS CloudFormation through change sets, driven by boto3 (cloudformation_cli)."""

import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from src.worker.domain.entities.worker import DeployParams, RepoParams, namespaced
from src.worker.domain.interfaces.engine import Argv, EngineOptionsError, Workspace
from src.worker.providers.engines.outputs_file import read_outputs
from src.worker.security.aws_endpoint import forced_endpoint_env
from src.worker.security.workspace_files import read_inside, write_inside

CLI = "src.worker.providers.engines.cloudformation_cli"
PARAMS_FILE = ".sld-cfn-parameters.json"
WORKER_ROOT = str(Path(__file__).resolve().parents[4])  # holds the `src` package
ACTIONS = frozenset({"plan", "apply", "destroy"})


class CloudFormationOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    template_file: str = "template.yaml"
    stack_name: str | None = None  # default: derived from the deploy
    # e.g. CAPABILITY_IAM, CAPABILITY_NAMED_IAM, CAPABILITY_AUTO_EXPAND
    capabilities: list[str] = []
    tags: dict[str, str] = {}
    role_arn: str | None = None  # service role CloudFormation assumes

    @field_validator("template_file")
    @classmethod
    def inside_checkout(cls, path: str) -> str:
        if Path(path).is_absolute() or ".." in Path(path).parts:
            raise ValueError("template_file must be a path inside the stack")
        return path


def parse_options(raw: dict[str, Any]) -> CloudFormationOptions:
    try:
        return CloudFormationOptions(**raw)
    except ValidationError as err:
        raise EngineOptionsError(f"Invalid cloudformation options: {err}") from err


class _TemplateLoader(yaml.SafeLoader):
    """Accepts CloudFormation short-form tags (!Ref, !Sub...) as plain data."""


_CONSTRUCTORS = {
    yaml.ScalarNode: yaml.SafeLoader.construct_scalar,
    yaml.SequenceNode: yaml.SafeLoader.construct_sequence,
    yaml.MappingNode: yaml.SafeLoader.construct_mapping,
}
_TemplateLoader.add_multi_constructor(
    "!", lambda loader, _suffix, node: _CONSTRUCTORS[type(node)](loader, node)
)


def default_stack_name(params: RepoParams) -> str:
    name = f"sld-{namespaced(params) or f'{params.stack_name}-{params.squad}-{params.environment}-{params.name}'}"
    return re.sub(r"[^A-Za-z0-9-]", "-", name)[:128]


class CloudFormationEngine:
    name = "cloudformation"
    actions = ACTIONS

    def validate_options(self, options: dict[str, Any]) -> None:
        parse_options(options)

    def install(self, params: DeployParams) -> Path:
        return Path(sys.executable).parent  # boto3 ships with the worker

    def write_state_config(self, params: DeployParams, workspace: Workspace) -> None:
        """Nothing to write: CloudFormation keeps the stack state."""

    def write_variables(self, params: DeployParams, workspace: Workspace) -> None:
        write_inside(
            workspace.run_root, workspace.path / PARAMS_FILE, json.dumps(params.variables or {})
        )

    def extra_env(self, params: DeployParams, workspace: Workspace) -> dict[str, str]:
        return {"PYTHONPATH": WORKER_ROOT}  # the CLI runs from the stack checkout

    def endpoint_env(self, env: dict[str, str]) -> dict[str, str]:
        """boto3 honours AWS_ENDPOINT_URL: only an operator-allowed one reaches it."""
        return forced_endpoint_env(env)

    def commands(self, action: str, params: DeployParams, workspace: Workspace) -> list[Argv]:
        options = parse_options(params.engine_options)
        argv = [
            sys.executable, "-P", "-m", CLI, action,  # -P: the checkout never shadows src
            "--stack", options.stack_name or default_stack_name(params),
            "--template", options.template_file,
            "--parameters", PARAMS_FILE,
            "--outputs-file", str(workspace.outputs_file),
            "--tags", json.dumps(options.tags),
        ]  # fmt: skip
        if options.capabilities:
            argv += ["--capabilities", *options.capabilities]
        if options.role_arn:
            argv += ["--role-arn", options.role_arn]
        return [argv]

    def discover_variables(self, params: RepoParams, workspace: Workspace) -> dict[str, Any]:
        template = workspace.path / parse_options(params.engine_options).template_file
        body = yaml.load(template.read_text(), Loader=_TemplateLoader) or {}
        return {
            "variable": {
                name: {
                    "type": definition.get("Type", "String"),
                    "default": definition.get("Default"),
                    "description": definition.get("Description", ""),
                }
                for name, definition in (body.get("Parameters") or {}).items()
            }
        }

    def outputs(
        self, params: DeployParams, workspace: Workspace, env: dict[str, str]
    ) -> dict[str, Any]:
        return read_outputs(workspace.outputs_file)

    def estimate_cost(self, params: DeployParams, workspace: Workspace) -> None:
        return None

    def estimate_inputs(self, params: DeployParams, workspace: Workspace) -> list[dict[str, Any]]:
        template = workspace.path / parse_options(params.engine_options).template_file
        (text,) = read_inside(workspace.path, [template])  # the template leaves the job
        body = yaml.load(text, Loader=_TemplateLoader) or {}
        return [{"format": "cloudformation-template", "project": params.name, "template": body}]
