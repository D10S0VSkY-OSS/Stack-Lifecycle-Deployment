# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Pulumi CLI. State must live in a persistent backend: the run dir is wiped."""

import json
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

from src.worker.domain.entities.worker import DeployParams, RepoParams, namespaced
from src.worker.domain.interfaces.engine import Argv, EngineOptionsError, Workspace
from src.worker.providers.hashicorp import download
from src.worker.security.workspace_files import write_inside

CONFIG_FILE = ".sld-pulumi-config.yaml"
ACTIONS = frozenset({"plan", "apply", "destroy"})


class PulumiOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    backend_url: str  # s3://bucket, azblob://..., gs://..., https://api.pulumi.com
    stack: str | None = None  # default: derived from the deploy
    secrets_provider: str | None = None  # passphrase, awskms://..., used on stack creation
    refresh: bool = False


def parse_options(raw: dict[str, Any]) -> PulumiOptions:
    try:
        options = PulumiOptions(**raw)
    except ValidationError as err:
        raise EngineOptionsError(f"Invalid pulumi options: {err}") from err
    if options.backend_url.startswith("file://"):
        raise EngineOptionsError("pulumi backend_url must be persistent; file:// is wiped")
    return options


def stack_name(params: DeployParams) -> str:
    default = namespaced(params) or f"{params.squad}-{params.environment}-{params.name}"
    return parse_options(params.engine_options).stack or re.sub(r"[^A-Za-z0-9_.-]", "-", default)


def _project(workspace: Workspace) -> dict[str, Any]:
    return yaml.safe_load((workspace.path / "Pulumi.yaml").read_text()) or {}


class PulumiEngine:
    name = "pulumi"
    actions = ACTIONS

    def validate_options(self, options: dict[str, Any]) -> None:
        parse_options(options)

    def install(self, params: DeployParams) -> Path:
        return download.install("pulumi", params.version)

    def write_state_config(self, params: DeployParams, workspace: Workspace) -> None:
        """Nothing to write: the backend comes from PULUMI_BACKEND_URL (extra_env)."""

    def write_variables(self, params: DeployParams, workspace: Workspace) -> None:
        project = _project(workspace)["name"]
        config = {
            key if ":" in key else f"{project}:{key}": value
            for key, value in (params.variables or {}).items()
        }
        write_inside(
            workspace.run_root, workspace.path / CONFIG_FILE, yaml.safe_dump({"config": config})
        )

    def extra_env(self, params: DeployParams, workspace: Workspace) -> dict[str, str]:
        # Per-process backend instead of `pulumi login`, which all tasks would share.
        return {
            "PULUMI_BACKEND_URL": parse_options(params.engine_options).backend_url,
            "PULUMI_HOME": str(workspace.binaries / "pulumi-home"),
            "PULUMI_SKIP_UPDATE_CHECK": "true",
        }

    def commands(self, action: str, params: DeployParams, workspace: Workspace) -> list[Argv]:
        options = parse_options(params.engine_options)
        tool = str(workspace.binaries / "pulumi")
        stack = stack_name(params)
        common = ["--non-interactive", "--color", "never", "--stack", stack,
                  "--config-file", CONFIG_FILE]  # fmt: skip
        select = [tool, "stack", "select", "--create", "--non-interactive", "--stack", stack]
        if options.secrets_provider:
            select += ["--secrets-provider", options.secrets_provider]
        refresh = ["--refresh"] if options.refresh else []
        setup = [[tool, "install"], select]
        by_action = {
            "plan": [*setup, [tool, "preview", "--diff", *refresh, *common]],
            "apply": [[tool, "up", "--yes", "--skip-preview", *refresh, *common]],
            "destroy": [*setup, [tool, "destroy", "--yes", *refresh, *common]],
        }
        return by_action[action]

    def discover_variables(self, params: RepoParams, workspace: Workspace) -> dict[str, Any]:
        schema = _project(workspace).get("config") or {}
        return {
            "variable": {
                name: spec if isinstance(spec, dict) else {"default": spec}
                for name, spec in schema.items()
            }
        }

    def outputs(
        self, params: DeployParams, workspace: Workspace, env: dict[str, str]
    ) -> dict[str, Any]:
        argv = [str(workspace.binaries / "pulumi"), "stack", "output", "--json",
                "--non-interactive", "--stack", stack_name(params)]  # fmt: skip
        done = subprocess.run(argv, cwd=workspace.path, env=env, capture_output=True,
                              text=True, timeout=300, check=True)  # fmt: skip
        return json.loads(done.stdout or "{}")

    def estimate_cost(self, params: DeployParams, workspace: Workspace) -> None:
        return None

    def estimate_inputs(self, params: DeployParams, workspace: Workspace) -> list[dict[str, Any]]:
        return []  # Coin reads no Pulumi preview yet
