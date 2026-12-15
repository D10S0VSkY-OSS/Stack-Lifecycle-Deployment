# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Port every IaC engine implements. Adding an engine never touches the pipeline."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from src.worker.domain.entities.worker import DeployParams, RepoParams

Argv = list[str]


class EngineOptionsError(ValueError):
    """The stack's engine options are unusable; the message goes to the user as is."""


@dataclass(frozen=True)
class Workspace:
    """Where a run happens: the checkout dir and the dir holding the tool."""

    path: Path
    binaries: Path = Path()
    # Worker-owned, outside the checkout: a repo must not choose what the worker reads.
    outputs_file: Path | None = None
    # The run dir holding the checkout (path may be a project_path inside it): what
    # SLD writes into the checkout must stay under it. None: path itself.
    root: Path | None = None

    @property
    def run_root(self) -> Path:
        return self.root or self.path


class EngineSetup(Protocol):
    def validate_options(self, options: dict[str, Any]) -> None:
        """Raise EngineOptionsError when the stack options are not usable."""

    def install(self, params: DeployParams) -> Path:
        """Make the tool available; return the directory that holds it."""

    def write_state_config(self, params: DeployParams, workspace: Workspace) -> None:
        """Point the tool at SLD's remote state, when the engine keeps state there."""

    def write_variables(self, params: DeployParams, workspace: Workspace) -> None:
        """Write the deploy variables where the commands below read them."""

    def extra_env(self, params: DeployParams, workspace: Workspace) -> dict[str, str]:
        """Engine environment on top of the worker env and the cloud credentials."""


class EngineCommands(Protocol):
    actions: frozenset[str]

    def commands(self, action: str, params: DeployParams, workspace: Workspace) -> list[Argv]:
        """Argv lists to run in order for one of `actions`."""


class EngineReports(Protocol):
    def discover_variables(self, params: RepoParams, workspace: Workspace) -> dict[str, Any]:
        """Return {"variable": {name: {...}}} describing what a deploy can set."""

    def outputs(
        self, params: DeployParams, workspace: Workspace, env: dict[str, str]
    ) -> dict[str, Any] | None:
        """Outputs SLD must publish after apply/destroy; None when they already live
        in a state SLD reads (terraform family)."""

    def estimate_cost(self, params: DeployParams, workspace: Workspace) -> dict[str, Any] | None:
        """Monthly cost estimate of the plan just made, or None."""

    def estimate_inputs(self, params: DeployParams, workspace: Workspace) -> list[dict[str, Any]]:
        """The plan just made as Coin `plans[]` entries; empty when Coin cannot read it."""


class IacEngine(EngineSetup, EngineCommands, EngineReports, Protocol):
    name: str
