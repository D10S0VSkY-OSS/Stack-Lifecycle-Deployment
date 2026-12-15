# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Notice drivers: plain functions from SLD facts to the candidates of one notice kind."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from src.assistant.domain.facts import (
    Baseline,
    DeploymentRun,
    DriftedDeployment,
    PolicyResult,
    ScheduleResult,
    StackCost,
)
from src.assistant.domain.notices import Candidate, Evidence, NoticeKind, Severity

FAILED_RUN = "FAILURE"
FAILED_SCHEDULE_RUNS = frozenset({"failed", "partial", "timed_out"})
SPIKE_RATIO = 1.25
"""A stack's monthly estimate this much above its baseline is a spike..."""
SPIKE_MIN_USD = 10.0
"""...when it also grew by at least this amount."""
BASELINE_DAYS = 7
"""A baseline older than this is replaced by the current estimate."""


def _deploy_link(deploy_id: int) -> Evidence:
    return Evidence("Deployment", f"/deployments/{deploy_id}")


def failed_deployment(run: DeploymentRun) -> Candidate | None:
    if run.status != FAILED_RUN:
        return None
    return Candidate(
        key=f"deploy:{run.deploy_id}",
        kind=NoticeKind.FAILED_DEPLOYMENT,
        squad=run.squad,
        severity=Severity.HIGH,
        title=f"{run.name} failed in {run.environment}",
        body=f"The last {run.action or 'run'} of {run.name} ({run.stack}) failed.",
        evidence=(_deploy_link(run.deploy_id),),
        facts={
            "deploy_id": run.deploy_id,
            "name": run.name,
            "stack": run.stack,
            "environment": run.environment,
            "action": run.action,
            "task_id": run.task_id,
        },
    )


def drift_detected(found: DriftedDeployment) -> Candidate:
    checked = found.checked_at.isoformat() if found.checked_at else None
    return Candidate(
        key=f"deploy:{found.deploy_id}",
        kind=NoticeKind.DRIFT_DETECTED,
        squad=found.squad,
        severity=Severity.WARNING,
        title=f"Drift in {found.name} ({found.environment})",
        body=f"The real infrastructure of {found.name} no longer matches its code.",
        evidence=(_deploy_link(found.deploy_id),),
        facts={
            "deploy_id": found.deploy_id,
            "name": found.name,
            "stack": found.stack,
            "environment": found.environment,
            "checked_at": checked,
        },
    )


def policy_violation(result: PolicyResult) -> Candidate | None:
    if result.matched <= 0:
        return None
    return Candidate(
        key=f"policy:{result.policy_id}",
        kind=NoticeKind.POLICY_VIOLATION,
        squad=result.squad,
        severity=Severity.WARNING if result.mode == "detect" else Severity.INFO,
        title=f"Policy {result.name}: {result.matched} resource(s) out of policy",
        body=f"The last run of {result.name} ({result.mode}) matched {result.matched} "
        f"resource(s) and acted on {result.acted}.",
        evidence=(Evidence("Policy", f"/policies/{result.policy_id}"),),
        facts={
            "policy_id": result.policy_id,
            "name": result.name,
            "mode": result.mode,
            "matched": result.matched,
            "acted": result.acted,
            "run_id": result.run_id,
        },
    )


def schedule_run_failed(result: ScheduleResult) -> Candidate | None:
    if result.run_status not in FAILED_SCHEDULE_RUNS:
        return None
    return Candidate(
        key=f"schedule:{result.schedule_id}",
        kind=NoticeKind.SCHEDULE_RUN_FAILED,
        squad=result.squad,
        severity=Severity.WARNING,
        title=f"Scheduled {result.action} {result.run_status.replace('_', ' ')}",
        body=f"The last scheduled {result.action} on {result.target_kind} "
        f"{result.target_id} ended as {result.run_status}. {result.detail}".strip(),
        evidence=(Evidence("Schedule", f"/schedules/{result.schedule_id}"),),
        facts={
            "schedule_id": result.schedule_id,
            "action": result.action,
            "target_kind": result.target_kind,
            "target_id": result.target_id,
            "run_status": result.run_status,
            "detail": result.detail,
        },
    )


def cost_spike(cost: StackCost, baseline: Baseline | None) -> Candidate | None:
    if baseline is None:
        return None
    delta = cost.monthly - baseline.monthly
    if cost.monthly < baseline.monthly * SPIKE_RATIO or delta < SPIKE_MIN_USD:
        return None
    return Candidate(
        key=f"stack:{cost.squad}:{cost.stack}",
        kind=NoticeKind.COST_SPIKE,
        squad=cost.squad,
        severity=Severity.WARNING,
        title=f"Estimated cost of {cost.stack} rose {delta:.2f} {cost.currency}/month",
        body=f"The deployments of {cost.stack} in {cost.squad} are estimated at "
        f"{cost.monthly:.2f} {cost.currency}/month, up from {baseline.monthly:.2f}.",
        evidence=(Evidence("Stack", f"/stacks/{cost.stack}"),),
        facts={
            "stack": cost.stack,
            "monthly": round(cost.monthly, 2),
            "baseline": round(baseline.monthly, 2),
            "delta": round(delta, 2),
            "currency": cost.currency,
        },
    )


def stale(baseline: Baseline | None, now: datetime) -> bool:
    """A missing or week-old baseline is replaced: a spike lasts one window at most."""
    return baseline is None or now - baseline.recorded_at >= timedelta(days=BASELINE_DAYS)


def found(rows: list, detect: Callable) -> list[Candidate]:
    return [c for c in (detect(row) for row in rows) if c is not None]
