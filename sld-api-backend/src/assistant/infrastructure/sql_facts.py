# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What notice drivers look at, read from SLD's own tables; plus the cost baselines."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from src.assistant.domain.facts import (
    Baseline,
    DeploymentRun,
    DriftedDeployment,
    PolicyResult,
    ScheduleResult,
    StackCost,
)
from src.assistant.infrastructure.models import CostBaselineRow
from src.deploy.infrastructure.models import Deploy
from src.policies.infrastructure.models import Policy, PolicyRun
from src.scheduler.infrastructure.models import Schedule, ScheduleRun
from src.tasks.infrastructure.models import CeleryTaskMeta, Tasks

RECENT = 5000
"""Most recent runs looked at; older ones cannot be the latest of a live deployment."""


def _latest(rows, key) -> dict:
    """First row per key of rows ordered newest first."""
    latest: dict = {}
    for row in rows:
        latest.setdefault(key(row), row)
    return latest


def monthly_of(cost: object) -> float:
    try:
        return float(cost.get("monthly") or 0) if isinstance(cost, dict) else 0.0
    except TypeError, ValueError:
        return 0.0


class SqlSldFacts:
    def __init__(self, db: Session) -> None:
        self._db = db

    def latest_runs(self) -> list[DeploymentRun]:
        rows = (
            self._db.query(Tasks.deploy_id, Tasks.task_id, Tasks.action, CeleryTaskMeta.status)
            .outerjoin(CeleryTaskMeta, CeleryTaskMeta.task_id == Tasks.task_id)
            .filter(Tasks.deploy_id.isnot(None))
            .order_by(Tasks.created_at.desc())
            .limit(RECENT)
            .all()
        )
        latest = _latest(rows, lambda r: r.deploy_id)
        deploys = self._db.query(Deploy).filter(Deploy.id.in_(list(latest))).all()
        return [
            DeploymentRun(
                d.id,
                d.name or "",
                d.squad,
                d.stack_name or "",
                d.environment or "",
                latest[d.id].action or "",
                latest[d.id].task_id,
                latest[d.id].status or "PENDING",
            )
            for d in deploys
        ]

    def drifted(self) -> list[DriftedDeployment]:
        rows = self._db.query(Deploy).filter(Deploy.drift.is_(True)).all()
        return [
            DriftedDeployment(
                d.id,
                d.name or "",
                d.squad,
                d.stack_name or "",
                d.environment or "",
                d.drift_checked_at,
            )
            for d in rows
        ]

    def policy_results(self) -> list[PolicyResult]:
        runs = self._db.query(PolicyRun).order_by(PolicyRun.id.desc()).limit(RECENT).all()
        latest = _latest(runs, lambda r: r.policy_id)
        policies = self._db.query(Policy).filter(Policy.enabled.is_(True)).all()
        return [
            PolicyResult(
                p.id,
                p.name,
                p.squad,
                p.mode,
                latest[p.id].id,
                latest[p.id].status,
                int(latest[p.id].matched_count or 0),
                int(latest[p.id].acted_count or 0),
            )
            for p in policies
            if p.id in latest
        ]

    def schedule_results(self) -> list[ScheduleResult]:
        runs = self._db.query(ScheduleRun).order_by(ScheduleRun.id.desc()).limit(RECENT).all()
        latest = _latest(runs, lambda r: r.schedule_id)
        schedules = self._db.query(Schedule).filter(Schedule.id.in_(list(latest))).all()
        return [
            ScheduleResult(
                s.id,
                s.squad,
                s.action,
                s.target_kind,
                s.target_id,
                latest[s.id].status,
                latest[s.id].detail or "",
            )
            for s in schedules
        ]

    def stack_costs(self) -> list[StackCost]:
        rows = self._db.query(Deploy.squad, Deploy.stack_name, Deploy.cost).all()
        totals: dict[tuple[str, str], float] = {}
        for squad, stack, cost in rows:
            if stack and isinstance(cost, dict):
                totals[(squad, stack)] = totals.get((squad, stack), 0.0) + monthly_of(cost)
        return [StackCost(squad, stack, total) for (squad, stack), total in totals.items()]


class SqlCostBaselines:
    def __init__(self, db: Session) -> None:
        self._db = db

    def all(self) -> dict[tuple[str, str], Baseline]:
        rows = self._db.query(CostBaselineRow).all()
        return {(r.squad, r.stack): Baseline(r.monthly, r.recorded_at) for r in rows}

    def put(self, squad: str, stack: str, monthly: float, now: datetime) -> None:
        row = self._db.get(CostBaselineRow, (squad, stack))
        row = row or CostBaselineRow(squad=squad, stack=stack)
        row.monthly, row.recorded_at = monthly, now
        self._db.add(row)
        self._db.commit()
