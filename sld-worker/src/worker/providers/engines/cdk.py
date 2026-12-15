# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""AWS CDK through `npx aws-cdk@<version>`; the worker image ships Node.js."""

import json
import os
import shutil
import socket
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, ValidationError

from src.worker.domain.entities.worker import DeployParams, RepoParams
from src.worker.domain.interfaces.engine import Argv, EngineOptionsError, Workspace
from src.worker.providers.engines.outputs_file import read_outputs
from src.worker.providers.hashicorp.download import checked_version
from src.worker.security.aws_endpoint import forced_endpoint_env
from src.worker.security.workspace_files import UnsafeWorkspaceWrite, read_inside, write_inside

CDK_JSON = "cdk.json"
VENV_SITE = f".venv/lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages"
ACTIONS = frozenset({"plan", "apply", "destroy"})


class CdkOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    stacks: list[str] = []  # empty means --all
    toolkit_stack_name: str | None = None
    exclusively: bool = False
    # `cdk bootstrap` before each deploy. Off by default: the toolkit stack it
    # creates grants AdministratorAccess to CloudFormation unless told otherwise.
    bootstrap: bool = False


def parse_options(raw: dict[str, Any]) -> CdkOptions:
    try:
        return CdkOptions(**raw)
    except ValidationError as err:
        raise EngineOptionsError(f"Invalid cdk options: {err}") from err


def dependency_commands(path: Path) -> list[Argv]:
    """Install the CDK app's own dependencies (TypeScript/JavaScript or Python)."""
    commands: list[Argv] = []
    if (path / "package.json").is_file():
        npm = "ci" if (path / "package-lock.json").is_file() else "install"
        commands.append(["npm", npm, "--no-audit", "--no-fund"])
    if (path / "requirements.txt").is_file():
        commands.append([sys.executable, "-m", "venv", ".venv"])
        commands.append([".venv/bin/pip", "install", "-q", "-r", "requirements.txt"])
    return commands


def by_ip(origin: str) -> str:
    """scheme://ip:port of an allowed origin (resolved by the worker, not the tenant)."""
    parsed = urlsplit(origin)
    found = socket.getaddrinfo(parsed.hostname, parsed.port, type=socket.SOCK_STREAM)
    family, *_, address = found[0]
    host = f"[{address[0]}]" if family == socket.AF_INET6 else address[0]
    return f"{parsed.scheme}://{host}" + (f":{parsed.port}" if parsed.port else "")


class CdkEngine:
    name = "cdk"
    actions = ACTIONS

    def validate_options(self, options: dict[str, Any]) -> None:
        parse_options(options)

    def install(self, params: DeployParams) -> Path:
        checked_version(params.version)
        npx = shutil.which("npx")
        if not npx:
            raise EngineOptionsError("AWS CDK needs Node.js (npx) on the worker")
        return Path(npx).parent

    def write_state_config(self, params: DeployParams, workspace: Workspace) -> None:
        """Nothing to write: CDK keeps state in CloudFormation."""

    def write_variables(self, params: DeployParams, workspace: Workspace) -> None:
        """Deploy variables become CDK context in cdk.json itself: its own "context"
        outranks cdk.context.json, so the defaults would win anywhere else."""
        cdk_json = workspace.path / CDK_JSON
        # A symlink is refused by write_inside; never read through one either.
        readable = cdk_json.is_file() and not cdk_json.is_symlink()
        config = json.loads(cdk_json.read_text()) if readable else {}
        config["context"] = config.get("context", {}) | (params.variables or {})
        write_inside(workspace.run_root, cdk_json, json.dumps(config))

    def extra_env(self, params: DeployParams, workspace: Workspace) -> dict[str, str]:
        venv = workspace.path / ".venv"  # created by dependency_commands for Python apps
        return {
            "VIRTUAL_ENV": str(venv),
            "PATH": f"{venv}/bin:{os.environ.get('PATH', '')}",
            # npx puts its own bin dir, which also holds the system python, first on
            # PATH: the app's `python` would not see the venv without this.
            "PYTHONPATH": str(workspace.path / VENV_SITE),
            "CDK_DISABLE_CLI_TELEMETRY": "true",  # nothing goes to AWS but the deploy
        }

    def endpoint_env(self, env: dict[str, str]) -> dict[str, str]:
        """Only an operator-allowed endpoint, and S3 at its IP: the CLI's SDK addresses
        a bucket as <bucket>.<host> (no such name) unless the host is an IP."""
        forced = forced_endpoint_env(env)
        origin = forced.get("AWS_ENDPOINT_URL")
        return forced | {"AWS_ENDPOINT_URL_S3": by_ip(origin)} if origin else forced

    def commands(self, action: str, params: DeployParams, workspace: Workspace) -> list[Argv]:
        options = parse_options(params.engine_options)
        cdk = ["npx", "--yes", f"aws-cdk@{checked_version(params.version)}"]
        targets = options.stacks or ["--all"]
        flags = ["--no-color", "--ci", "--no-notices"]  # notices: a fetch from AWS hosts
        if options.toolkit_stack_name:
            flags += ["--toolkit-stack-name", options.toolkit_stack_name]
        bootstrap = [[*cdk, "bootstrap", *flags]] if options.bootstrap else []
        if options.exclusively:
            flags.append("--exclusively")
        deps = dependency_commands(workspace.path)
        deploy = [*cdk, "deploy", *targets, *flags, "--require-approval", "never",
                  "--outputs-file", str(workspace.outputs_file)]  # fmt: skip
        by_action = {
            "plan": [*deps, [*cdk, "diff", *targets, *flags]],
            "apply": [*bootstrap, deploy],
            "destroy": [*deps, [*cdk, "destroy", *targets, *flags, "--force"]],
        }
        return by_action[action]

    def discover_variables(self, params: RepoParams, workspace: Workspace) -> dict[str, Any]:
        cdk_json = workspace.path / "cdk.json"
        context = json.loads(cdk_json.read_text()).get("context", {}) if cdk_json.is_file() else {}
        return {"variable": {key: {"default": value} for key, value in context.items()}}

    def outputs(
        self, params: DeployParams, workspace: Workspace, env: dict[str, str]
    ) -> dict[str, Any]:
        by_stack = read_outputs(workspace.outputs_file)
        return {
            f"{stack}.{key}": value
            for stack, outs in by_stack.items()
            for key, value in outs.items()
        }

    def estimate_cost(self, params: DeployParams, workspace: Workspace) -> None:
        return None

    def estimate_inputs(self, params: DeployParams, workspace: Workspace) -> list[dict[str, Any]]:
        """`cdk diff` synthesized cdk.out: one template per stack, nested ones skipped."""
        out = workspace.path / "cdk.out"
        if not out.is_dir() or out.is_symlink():
            return []
        found = [p for p in sorted(out.glob("*.template.json"))
                 if not p.name.endswith(".nested.template.json")]  # fmt: skip
        if out.resolve().parent != workspace.path.resolve():
            raise UnsafeWorkspaceWrite("cdk.out is outside the checkout")
        return [
            {"format": "cloudformation-template", "project": path.name.split(".")[0],
             "template": json.loads(text)}
            for path, text in zip(found, read_inside(out, found), strict=True)
        ]  # fmt: skip
