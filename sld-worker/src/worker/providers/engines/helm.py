# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A Helm chart from the stack's repository, released into the account's cluster.

`plan` is a server-side dry run of the upgrade, `apply` upgrades or installs and waits,
`destroy` uninstalls. The cluster is the kubeconfig SLD wrote from the Kubernetes
account (KUBECONFIG); deploy variables become one values file, after the chart's.
No plugin, post-renderer or repository login is ever passed: a chart only renders.
"""

from __future__ import annotations

import os
import re
import shutil
import socket
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError, field_validator, model_validator

from src.worker.domain.entities.worker import DeployParams, RepoParams
from src.worker.domain.interfaces.engine import Argv, EngineOptionsError, Workspace
from src.worker.security.kube_target import public
from src.worker.security.workspace_files import read_inside, write_inside

VALUES_FILE = ".sld-helm-values.json"
ACTIONS = frozenset({"plan", "apply", "destroy"})
LABEL = re.compile(r"[a-z0-9]([-a-z0-9]{0,51}[a-z0-9])?")
CHART_NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,99}")
VERSION = re.compile(r"[0-9A-Za-z.+^~<>=*, -]{1,64}")
# The release's label naming the SLD deployment, read back by the Kubernetes view.
DEPLOYMENT_LABEL = "sld-deployment"
TIMEOUT = "10m"


def inside(path: str) -> str:
    if path.startswith(("/", "-")) or ".." in path.split("/"):
        raise ValueError("must be a path inside the stack")
    return path


class HelmOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    chart: str = "."
    # A chart repository (https): `chart` is then a chart's name in it, not a path.
    repository: str | None = None
    version: str | None = None  # a version or range of the repository's chart
    release: str | None = None  # default: the deployment's name
    namespace: str = "default"
    values_files: list[str] = []
    create_namespace: bool = False

    @field_validator("repository")
    @classmethod
    def _repository(cls, url: str | None) -> str | None:
        if url is not None:
            checked_repository(url)
        return url

    @field_validator("version")
    @classmethod
    def _version(cls, version: str | None) -> str | None:
        if version is not None and not VERSION.fullmatch(version):
            raise ValueError("a chart version or range, e.g. 1.2.3 or ^1.2")
        return version

    @model_validator(mode="after")
    def _chart(self) -> HelmOptions:
        if self.repository is None:
            inside(self.chart)
            if self.version is not None:
                raise ValueError("version needs a repository")
        elif not CHART_NAME.fullmatch(self.chart):
            raise ValueError("with a repository, chart is the chart's name in it")
        return self

    @field_validator("values_files")
    @classmethod
    def _values(cls, paths: list[str]) -> list[str]:
        return [inside(p) for p in paths]

    @field_validator("release", "namespace")
    @classmethod
    def _label(cls, name: str | None) -> str | None:
        if name is not None and not LABEL.fullmatch(name):
            raise ValueError("lowercase letters, digits and '-', up to 53 characters")
        return name


def parse_options(raw: dict[str, Any]) -> HelmOptions:
    try:
        return HelmOptions(**raw)
    except ValidationError as err:
        raise EngineOptionsError(f"Invalid helm options: {err}") from err


def release_of(params: DeployParams, options: HelmOptions) -> str:
    if options.release:
        return options.release
    name = re.sub(r"[^a-z0-9-]+", "-", params.name.lower()).strip("-")[:53].strip("-")
    if not LABEL.fullmatch(name):
        raise EngineOptionsError("set engine option `release`: the name is not a valid release")
    return name


# Read once, at import: during a run os.environ also holds the tenant's variables.
CONTAINER_RUNNER = os.getenv("SLD_JOB_RUNNER", "inline").strip().lower() == "container"


def checked_repository(url: str) -> str:
    """https only, no credentials in it, and a host that resolves to public addresses.
    Only behind the container runner: helm follows the URLs of the repository's
    index.yaml, and only the egress proxy checks each connection it makes."""
    if not CONTAINER_RUNNER:
        raise ValueError("a chart repository needs the container runner (SLD_JOB_RUNNER=container)")
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError("an https chart repository URL without credentials")
    try:
        found = socket.getaddrinfo(parts.hostname, parts.port or 443, type=socket.SOCK_STREAM)
    except OSError as err:
        raise ValueError("the chart repository does not resolve") from err
    if not all(public(info[4][0]) for info in found):
        raise ValueError("the chart repository must be a public host")
    return url


def _from_repository(options: HelmOptions) -> list[str]:
    if options.repository is None:
        return []
    version = [f"--version={options.version}"] if options.version else []
    return [f"--repo={options.repository}", *version]


def image_tool(name: str) -> Path:
    found = shutil.which(name)
    if found is None:
        raise EngineOptionsError(f"{name} is not installed on this worker")
    return Path(found).parent


class HelmEngine:
    name = "helm"
    actions = ACTIONS

    def validate_options(self, options: dict[str, Any]) -> None:
        parse_options(options)

    def install(self, params: DeployParams) -> Path:
        """The image's helm; the stack's version is not used (as cloudformation)."""
        return image_tool("helm")

    def write_state_config(self, params: DeployParams, workspace: Workspace) -> None:
        """Helm keeps its release in the cluster."""

    def write_variables(self, params: DeployParams, workspace: Workspace) -> None:
        dump = yaml.safe_dump(params.variables or {}, sort_keys=True)
        write_inside(workspace.run_root, workspace.path / VALUES_FILE, dump)

    def extra_env(self, params: DeployParams, workspace: Workspace) -> dict[str, str]:
        home = workspace.run_root / ".helm"
        return {
            "HELM_CACHE_HOME": str(home / "cache"),
            "HELM_CONFIG_HOME": str(home / "config"),
            "HELM_DATA_HOME": str(home / "data"),
            "HELM_PLUGINS": str(home / "no-plugins"),
        }

    def commands(self, action: str, params: DeployParams, workspace: Workspace) -> list[Argv]:
        options = parse_options(params.engine_options)
        helm, release = str(workspace.binaries / "helm"), release_of(params, options)
        target = ["--namespace", options.namespace]
        if action == "destroy":
            return [
                [
                    helm,
                    "uninstall",
                    release,
                    *target,
                    "--ignore-not-found",
                    "--wait",
                    f"--timeout={TIMEOUT}",
                ]
            ]
        values = [f"--values={v}" for v in [*options.values_files, VALUES_FILE]]
        upgrade = [helm, "upgrade", "--install", release, options.chart, *target, *values]
        upgrade += ["--create-namespace"] if options.create_namespace else []
        upgrade += [f"--labels={DEPLOYMENT_LABEL}={release}"]
        upgrade += _from_repository(options)
        dependencies = [[helm, "dependency", "build", options.chart]]
        local = options.repository is None
        has_lock = local and (workspace.path / options.chart / "Chart.lock").is_file()
        setup = dependencies if has_lock else []
        if action == "plan":
            return [*setup, [*upgrade, "--dry-run=server"]]
        return [*setup, [*upgrade, "--wait", f"--timeout={TIMEOUT}"]]

    def discover_variables(self, params: RepoParams, workspace: Workspace) -> dict[str, Any]:
        """The chart's top-level values that are text, numbers or booleans."""
        chart = workspace.path / parse_options(params.engine_options).chart / "values.yaml"
        if not chart.is_file():
            return {"variable": {}}
        values = yaml.safe_load(read_inside(workspace.path, [chart])[0])
        if not isinstance(values, dict):
            return {"variable": {}}
        plain = (str, bool, int, float)
        return {"variable": {k: {"default": v} for k, v in values.items() if isinstance(v, plain)}}

    def outputs(
        self, params: DeployParams, workspace: Workspace, env: dict[str, str]
    ) -> dict[str, Any]:
        options = parse_options(params.engine_options)
        return {"release": release_of(params, options), "namespace": options.namespace}

    def estimate_cost(self, params: DeployParams, workspace: Workspace) -> None:
        return None

    def estimate_inputs(self, params: DeployParams, workspace: Workspace) -> list[dict[str, Any]]:
        return []
