# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The SLD facts notice drivers look at, and the port that reads them."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class DeploymentRun:
    """A deployment with the status of its latest run."""

    deploy_id: int
    name: str
    squad: str
    stack: str
    environment: str
    action: str
    task_id: str
    status: str


@dataclass(frozen=True)
class DriftedDeployment:
    deploy_id: int
    name: str
    squad: str
    stack: str
    environment: str
    checked_at: datetime | None


@dataclass(frozen=True)
class PolicyResult:
    """The latest run of an enabled policy."""

    policy_id: int
    name: str
    squad: str
    mode: str
    run_id: int
    status: str
    matched: int
    acted: int


@dataclass(frozen=True)
class ScheduleResult:
    """The latest run of a schedule."""

    schedule_id: int
    squad: str
    action: str
    target_kind: str
    target_id: int | None
    run_status: str
    detail: str


@dataclass(frozen=True)
class StackCost:
    squad: str
    stack: str
    monthly: float
    currency: str = "USD"


@dataclass(frozen=True)
class Baseline:
    monthly: float
    recorded_at: datetime


class SldFacts(Protocol):
    def latest_runs(self) -> list[DeploymentRun]: ...

    def drifted(self) -> list[DriftedDeployment]: ...

    def policy_results(self) -> list[PolicyResult]: ...

    def schedule_results(self) -> list[ScheduleResult]: ...

    def stack_costs(self) -> list[StackCost]: ...


class CostBaselines(Protocol):
    def all(self) -> dict[tuple[str, str], Baseline]:
        """Baselines by (squad, stack)."""
        ...

    def put(self, squad: str, stack: str, monthly: float, now: datetime) -> None: ...
