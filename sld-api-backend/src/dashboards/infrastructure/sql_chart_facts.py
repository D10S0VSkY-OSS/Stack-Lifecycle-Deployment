# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Chart facts read from SLD's deployments, tasks and cloud accounts, scoped by squad
(v1) or by the (project, environment) places a v2 caller reaches.

shortcut: rows are fetched (capped at MAX_ROWS) and aggregated in Python, the same on
Postgres, MySQL and SQLite. Move the grouping to SQL if charts get slow."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from functools import cached_property

from sqlalchemy.orm import Session

from src.assistant.infrastructure.sql_facts import monthly_of
from src.cloud_accounts.infrastructure import v1_accounts
from src.dashboards.domain.charts import Fact, Metric
from src.deploy.domain.cloud import engine_of
from src.deploy.infrastructure.models import Deploy
from src.stacks.infrastructure.models import Stack
from src.tasks.infrastructure.models import CeleryTaskMeta, Tasks
from src.tenancy.infrastructure.scoped import place_clause

MAX_ROWS = 20_000
FAILED = "FAILURE"
PROVIDERS = ("aws", "azure", "gcp", "custom")


def _minutes(started: datetime | None, done: datetime | None) -> float | None:
    """Tasks record local time, Celery records UTC: bring the start to UTC first."""
    if started is None or done is None:
        return None
    started_utc = started.astimezone().replace(tzinfo=None) - started.astimezone().utcoffset()
    minutes = (done - started_utc).total_seconds() / 60
    return minutes if minutes >= 0 else None


class SqlChartFacts:
    """`places`: project ids or (project, environment) places, None = no place filter."""

    def __init__(self, db: Session, places: set | None = None) -> None:
        self._db = db
        self._places = places
        self._readers: dict[Metric, Callable[[datetime | None, frozenset | None], list[Fact]]] = {
            Metric.DEPLOYMENTS: self._deployments,
            Metric.RUNS: lambda since, squads: self._runs(since, squads),
            Metric.FAILURES: lambda since, squads: [
                f for f in self._runs(since, squads) if f.labels["status"] == FAILED
            ],
            Metric.APPLY_DURATION: self._durations,
            Metric.COST: self._costs,
        }

    def facts(
        self, metric: Metric, since: datetime | None, squads: frozenset[str] | None
    ) -> list[Fact]:
        return self._readers[metric](since, squads)

    def _providers(self) -> dict[tuple[str, str], str]:
        found: dict[tuple[str, str], str] = {}
        for name in PROVIDERS:
            for row in v1_accounts.rows(self._db, name):
                found.setdefault((row.squad, row.environment), name)
        return found

    @cached_property
    def _engines(self) -> dict[str, str]:
        """IaC engine of each stack, by name (read through the session's workspace)."""
        rows = self._db.query(Stack.stack_name, Stack.iac_type).all()
        return {name: engine_of(iac_type) for name, iac_type in rows}

    def _placed(self, query):
        """A task without a deployment has no place: under a place filter it is left out."""
        if self._places is None:
            return query
        return query.filter(place_clause(Deploy.project_id, Deploy.environment_id, self._places))

    def _deploys(self, since: datetime | None, squads: frozenset | None):
        query = self._placed(self._db.query(Deploy))
        if squads is not None:
            query = query.filter(Deploy.squad.in_(sorted(squads)))
        if since is not None:
            query = query.filter(Deploy.created_at >= since)
        return query.order_by(Deploy.id.desc()).limit(MAX_ROWS).all()

    def _labels(self, deploy, providers: dict) -> dict[str, str]:
        return {
            "squad": deploy.squad,
            "environment": deploy.environment or "unknown",
            "stack": deploy.stack_name or "unknown",
            "provider": providers.get((deploy.squad, deploy.environment), "unknown"),
            "engine": self._engines.get(deploy.stack_name, "unknown"),
        }

    def _deployments(self, since: datetime | None, squads: frozenset | None) -> list[Fact]:
        deploys, providers = self._deploys(since, squads), self._providers()
        runs = reversed(self._runs(None, squads))  # oldest first: the latest run wins
        status = {f.labels["deploy_id"]: f.labels["status"] for f in runs}
        drift = {True: "yes", False: "no", None: "unknown"}
        return [
            Fact(
                d.created_at,
                1.0,
                self._labels(d, providers)
                | {
                    "status": status.get(str(d.id), "NONE"),
                    "drift": drift[d.drift],
                },
            )
            for d in deploys
        ]

    def _task_rows(self, since: datetime | None, squads: frozenset | None):
        query = self._placed(
            self._db.query(Tasks, CeleryTaskMeta.status, CeleryTaskMeta.date_done, Deploy)
            .outerjoin(CeleryTaskMeta, CeleryTaskMeta.task_id == Tasks.task_id)
            .outerjoin(Deploy, Deploy.id == Tasks.deploy_id)
            .filter(Tasks.deploy_id.isnot(None))
        )
        if squads is not None:
            query = query.filter(Tasks.squad.in_(sorted(squads)))
        if since is not None:
            query = query.filter(Tasks.created_at >= since)
        return query.order_by(Tasks.created_at.desc()).limit(MAX_ROWS).all()

    def _runs(self, since: datetime | None, squads: frozenset | None) -> list[Fact]:
        """Newest first, so the first fact per deployment is its latest run."""
        providers, facts = self._providers(), []
        for task, status, done, deploy in self._task_rows(since, squads):
            labels = self._labels(deploy, providers) if deploy else {"squad": task.squad}
            labels |= {
                "status": status or "PENDING",
                "action": task.action or "unknown",
                "deploy_id": str(task.deploy_id),
                "done": done,
            }
            facts.append(Fact(task.created_at, 1.0, labels))
        return facts

    def _durations(self, since: datetime | None, squads: frozenset | None) -> list[Fact]:
        timed = ((f, _minutes(f.at, f.labels["done"])) for f in self._runs(since, squads))
        return [Fact(f.at, minutes, f.labels) for f, minutes in timed if minutes is not None]

    def _costs(self, since: datetime | None, squads: frozenset | None) -> list[Fact]:
        providers = self._providers()
        return [
            Fact(d.created_at, monthly_of(d.cost), self._labels(d, providers))
            for d in self._deploys(None, squads)
            if isinstance(d.cost, dict)
        ]
