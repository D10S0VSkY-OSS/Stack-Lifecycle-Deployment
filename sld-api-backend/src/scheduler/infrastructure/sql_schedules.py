# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Schedules and their runs of one workspace (v2), keyset by id."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from src.scheduler.domain.actions import SCAN_KINDS
from src.scheduler.infrastructure.models import Schedule, ScheduleRun
from src.shared_kernel.domain.pagination import PageRequest
from src.tenancy.infrastructure.scoped import ScopedRepository


def _after(query, column, cursor: str | None):
    """Newest first; the cursor is the id of the last item seen."""
    if cursor and cursor.isdigit():
        query = query.filter(column < int(cursor))
    return query.order_by(column.desc())


class SqlSchedules(ScopedRepository):
    """`visible`: project ids the caller reaches, None = every one (workspace-wide)."""

    model = Schedule

    def __init__(self, db: Session, workspace_id, visible: set | None = None) -> None:
        super().__init__(db, workspace_id)
        self._visible = visible

    def _query(self):
        query = super()._query()
        if self._visible is None:
            return query
        return query.filter(Schedule.project_id.in_(self._visible))

    def page(self, request: PageRequest, deployment_id: int | None = None) -> list[Schedule]:
        query = self._query()
        if deployment_id is not None:
            query = query.filter(Schedule.deploy_id == deployment_id)
        return _after(query, Schedule.id, request.cursor).limit(request.limit + 1).all()

    def find(self, schedule_id: str) -> Schedule | None:
        if not schedule_id.isdigit():
            return None
        return self._query().filter(Schedule.id == int(schedule_id)).first()

    def create(self, **fields) -> Schedule:
        row = Schedule(**fields)
        self._add(row)
        self._db.commit()
        self._db.refresh(row)
        return row

    def save(self) -> None:
        self._db.commit()

    def delete(self, row: Schedule) -> None:
        self._db.delete(row)
        self._db.commit()

    def runs(self, schedule: Schedule, request: PageRequest) -> list[ScheduleRun]:
        query = self._db.query(ScheduleRun).filter(
            ScheduleRun.workspace_id == self.workspace_id,
            ScheduleRun.schedule_id == schedule.id,
        )
        return _after(query, ScheduleRun.id, request.cursor).limit(request.limit + 1).all()


@dataclass(frozen=True)
class Target:
    """What a schedule acts on, as the dispatcher and Casbin need it."""

    kind: str
    target_id: int
    squad: str
    project_id: object = None
    environment_id: object = None


def _deployment(db: Session, target_id: int) -> Target | None:
    from src.shared.helpers.get_data import deploy

    row = deploy(db, deploy_id=target_id)
    if row is None:
        return None
    return Target("deploy", row.id, row.squad, row.project_id, row.environment_id)


def _policy(db: Session, target_id: int) -> Target | None:
    from src.policies.infrastructure import repositories as policies

    row = policies.get_policy(db, target_id)
    return Target("policy", row.id, row.squad, row.project_id) if row else None


def _account_of(provider: str, kind: str):
    def find(db: Session, target_id: int) -> Target | None:
        from src.cloud_accounts.infrastructure import v1_accounts

        row = v1_accounts.find(db, provider, target_id)
        return Target(kind, row.id, row.squad) if row else None

    return find


_FINDERS = {
    "deployment_id": _deployment,
    "policy_id": _policy,
    **{kind: _account_of(provider, kind) for provider, kind in SCAN_KINDS.items()},
}


def find_target(db: Session, field: str, target_id: int) -> Target | None:
    """The session is bound to the workspace (v1 scope): another tenant's id is None."""
    return _FINDERS[field](db, target_id)
