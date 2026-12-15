# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Terragrunt: a single unit or a whole stack (--all), with every `terragrunt run` flag.

Without flags the commands are the plain `terragrunt <command>` shortcuts SLD has
always run, so every terragrunt version keeps working. With flags they become
`terragrunt run <flags> -- <command>`, which needs terragrunt v0.74 or newer.
"""

import json
import os
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from src.worker.cost import estimate_from_plan_file, plan_json_of
from src.worker.domain.entities.worker import DeployParams, RepoParams
from src.worker.domain.interfaces.engine import Argv, EngineOptionsError, Workspace
from src.worker.providers.engines.hashicorp import INIT_ARGS, TERRAFORM_ACTIONS, terraform_plans
from src.worker.providers.engines.terragrunt_flags import SWITCHES, VALUED
from src.worker.providers.engines.terragrunt_inputs import discover_variables, manages_backend
from src.worker.providers.hashicorp import download
from src.worker.providers.hashicorp.aws_endpoints import AwsProvidersUnreadable, checked_origin
from src.worker.providers.hashicorp.endpoint_shim import REAL_TF_ENV, SHIM_NAME, write_shim
from src.worker.providers.hashicorp.templates import write_backend
from src.worker.security.workspace_files import read_inside

FlagValue = bool | int | str | list[str]
PLANS_DIR = ".sld-plans"


def plans_json_dir(workspace: Workspace) -> Path:
    """Beside the outputs file, in the job's own scratch dir: never in the checkout,
    so the repository cannot plant it."""
    return workspace.outputs_file.parent / "plans-json"


PLAN_DIR_FLAGS = frozenset({"out-dir", "json-out-dir"})
MINIMUM_RUN_VERSION = (0, 74, 0)  # first release with `run`, --tf-path and --out-dir


def _default_tf_version() -> str:
    return os.getenv("SLD_TERRAGRUNT_TF_VERSION", "1.6.5")


class TerragruntOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tf_binary: Literal["terraform", "tofu"] = "terraform"
    tf_version: str = Field(default_factory=_default_tf_version)
    flags: dict[str, FlagValue] = {}
    tf_args: list[str] = []  # appended to the terraform command, e.g. ["-target=module.vpc"]
    sld_backend: bool | None = None  # default: single units without their own backend

    @field_validator("flags")
    @classmethod
    def known_flags(cls, flags: dict[str, FlagValue]) -> dict[str, FlagValue]:
        for name, value in flags.items():
            if name in SWITCHES and not isinstance(value, bool):
                raise ValueError(f"--{name} is a switch; use true or false")
            if name not in SWITCHES and name not in VALUED:
                raise ValueError(f"--{name} is not a `terragrunt run` flag SLD supports")
        return flags

    @property
    def run_all(self) -> bool:
        return bool(self.flags.get("all"))


def parse_options(raw: dict[str, Any]) -> TerragruntOptions:
    try:
        return TerragruntOptions(**raw)
    except ValidationError as err:
        raise EngineOptionsError(f"Invalid terragrunt options: {err}") from err


def require_run_command(version: str) -> None:
    parts = tuple(int(n) for n in download.checked_version(version).split("-")[0].split("."))
    if parts < MINIMUM_RUN_VERSION:
        minimum = ".".join(map(str, MINIMUM_RUN_VERSION))
        raise EngineOptionsError(
            f"Terragrunt {version} has no `run` command; flags need v{minimum} or newer"
        )


def flag_argv(flags: dict[str, FlagValue]) -> Argv:
    argv: Argv = []
    for name, value in flags.items():
        if value is True:
            argv.append(f"--{name}")
        elif value is not False:
            for item in value if isinstance(value, list) else [value]:
                argv += [f"--{name}", str(item)]
    return argv


def _prefix(tool: str, flags: dict[str, FlagValue]) -> Argv:
    return [tool, "run", *flag_argv(flags), "--"] if flags else [tool]


def _tf_dir(options: TerragruntOptions) -> Path:
    return download.install(options.tf_binary, options.tf_version)


class TerragruntEngine:
    name = "terragrunt"
    actions = TERRAFORM_ACTIONS

    def validate_options(self, options: dict[str, Any]) -> None:
        parse_options(options)

    def install(self, params: DeployParams) -> Path:
        options = parse_options(params.engine_options)
        if options.flags:
            require_run_command(params.version)
        _tf_dir(options)
        return download.install("terragrunt", params.version)

    def write_state_config(self, params: DeployParams, workspace: Workspace) -> None:
        options = parse_options(params.engine_options)
        default = not options.run_all and not manages_backend(workspace.path)
        if default if options.sld_backend is None else options.sld_backend:
            write_backend(params, workspace)

    def write_variables(self, params: DeployParams, workspace: Workspace) -> None:
        """Nothing to write: variables travel as TF_VAR_* (see extra_env), so they
        never clash with the module's `inputs` (terragrunt inputs win on collision)."""

    def write_endpoints(self, workspace: Workspace, credentials: dict[str, str]) -> None:
        """An operator-allowed AWS endpoint is forced by a --tf-path shim that writes the
        override where terragrunt runs terraform (endpoint_shim.py)."""
        origin = checked_origin(credentials)
        if origin is None:
            return
        if workspace.outputs_file is None:
            raise AwsProvidersUnreadable("no worker-owned folder for the endpoint shim")
        write_shim(workspace.outputs_file.parent, workspace.run_root, origin)

    def extra_env(self, params: DeployParams, workspace: Workspace) -> dict[str, str]:
        options = parse_options(params.engine_options)
        tf_dir = _tf_dir(options)
        real_tf = str(tf_dir / options.tf_binary)
        shim = workspace.outputs_file.parent / SHIM_NAME if workspace.outputs_file else None
        tf_path = str(shim) if shim and shim.is_file() else real_tf
        env = {
            f"TF_VAR_{key}": value if isinstance(value, str) else json.dumps(value)
            for key, value in (params.variables or {}).items()
        }
        # Env, not flags: honoured by old (TERRAGRUNT_*) and new (TG_*) releases alike.
        return env | {
            "TERRAGRUNT_NON_INTERACTIVE": "true",
            "TG_NON_INTERACTIVE": "true",
            "TERRAGRUNT_TFPATH": tf_path,
            "TG_TF_PATH": tf_path,
            REAL_TF_ENV: real_tf,
            "PATH": f"{tf_dir}{os.pathsep}{os.environ.get('PATH', '')}",
        }

    def commands(self, action: str, params: DeployParams, workspace: Workspace) -> list[Argv]:
        options = parse_options(params.engine_options)
        tool = str(workspace.binaries / "terragrunt")
        flags = dict(options.flags)
        if options.run_all:
            flags.setdefault("out-dir", str(workspace.path / PLANS_DIR))
        # Plan JSON per unit, for Coin (only on plan: apply reads the binary plans).
        plan_flags = flags
        if options.run_all and "json-out-dir" not in flags:
            plan_flags = flags | {"json-out-dir": str(plans_json_dir(workspace))}
        # Saved plans are for plan/apply only; with --out-dir others would look for one.
        no_plans = {k: v for k, v in flags.items() if k not in PLAN_DIR_FLAGS}
        run, run_no_plans = _prefix(tool, flags), _prefix(tool, no_plans)
        # --all auto-approves and saves plans under --out-dir: no plan file per unit.
        single = not options.run_all
        approve = ["-auto-approve"] if single else []
        plan_out = [f"-out={params.name}.tfplan"] if single else []
        saved_plan = [f"{params.name}.tfplan"] if single else []
        args = options.tf_args
        by_action = {
            "plan": [[*run_no_plans, *INIT_ARGS],
                     [*_prefix(tool, plan_flags), "plan", "-input=false", "-refresh", "-no-color",
                      *plan_out, *args]],
            "apply": [[*run, "apply", "-input=false", *approve, "-no-color", *args, *saved_plan]],
            "destroy": [[*run_no_plans, *INIT_ARGS],
                        [*run_no_plans, "destroy", "-input=false", *approve, "-no-color", *args]],
            "drift": [[*run_no_plans, *INIT_ARGS],
                      [*run_no_plans, "plan", "-input=false", "-refresh", "-no-color",
                       "-detailed-exitcode", *args]],
            # Unknown flags go to terraform, so `plan -generate-config-out` works as is;
            # generated.tf lands in .terragrunt-cache (the pipeline looks for it there).
            "import": [[*run_no_plans, *INIT_ARGS],
                       [*run_no_plans, "plan", "-input=false", "-no-color",
                        "-generate-config-out=generated.tf", *args]],
        }  # fmt: skip
        return by_action[action]

    def discover_variables(self, params: RepoParams, workspace: Workspace) -> dict[str, Any]:
        return discover_variables(workspace.path)

    def outputs(self, params: DeployParams, workspace: Workspace, env: dict[str, str]) -> None:
        return None  # the API reads them from the terraform state

    def estimate_inputs(self, params: DeployParams, workspace: Workspace) -> list[dict[str, Any]]:
        """One entry per unit: --all leaves JSON plans in plans_json_dir()."""
        if not parse_options(params.engine_options).run_all:
            tool = str(workspace.binaries / "terragrunt")
            plan = plan_json_of(tool, f"{params.name}.tfplan", cwd=str(workspace.path))
            return terraform_plans(params.name, plan)
        root = plans_json_dir(workspace)
        if not root.is_dir() or root.is_symlink():
            return []
        paths = sorted(root.rglob("*.json"))
        units = [path.parent.relative_to(root).as_posix() for path in paths]
        return [
            terraform_plans(params.name if unit == "." else unit, json.loads(text))[0]
            for unit, text in zip(units, read_inside(root, paths), strict=True)
        ]

    def estimate_cost(self, params: DeployParams, workspace: Workspace) -> dict[str, Any] | None:
        if parse_options(params.engine_options).run_all:
            return None  # one plan per unit under --out-dir, no single plan file
        tool = str(workspace.binaries / "terragrunt")
        return estimate_from_plan_file(tool, f"{params.name}.tfplan", cwd=str(workspace.path))
