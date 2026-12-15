# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Tasks of one workspace (v2), newest first; keyset on (created_at, task_id)."""

from datetime import datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from src.deploy.infrastructure.models import Deploy
from src.shared_kernel.domain.pagination import PageRequest
from src.tasks.infrastructure.models import Tasks
from src.tenancy.infrastructure.scoped import ScopedRepository, as_places, place_clause

SEPARATOR = "|"  # task ids are UUIDs: never hold one


def cursor_of(row: Tasks) -> str:
    return f"{row.created_at.isoformat() if row.created_at else ''}{SEPARATOR}{row.task_id}"


def _after(query, cursor: str | None):
    moment, _, task_id = (cursor or "").partition(SEPARATOR)
    try:
        when = datetime.fromisoformat(moment)
    except ValueError:
        return query
    older = or_(Tasks.created_at < when, and_(Tasks.created_at == when, Tasks.task_id < task_id))
    return query.filter(older)


class SqlTasks(ScopedRepository):
    """`visible`: project ids or (project, environment) places, None = every one.

    A task has no environment of its own: a place narrower than its project reaches the
    tasks of the deployments in that place."""

    model = Tasks

    def __init__(self, db: Session, workspace_id, visible: set | None = None) -> None:
        super().__init__(db, workspace_id)
        self._visible = visible

    def _query(self):
        query = super()._query()
        if self._visible is None:
            return query
        places = as_places(self._visible)
        whole = {p for p, e in places if p and e is None}
        placed = select(Deploy.id).where(
            Deploy.workspace_id == self.workspace_id,
            place_clause(Deploy.project_id, Deploy.environment_id, places),
        )
        return query.filter(or_(Tasks.project_id.in_(whole), Tasks.deploy_id.in_(placed)))

    def page(self, request: PageRequest, deployment_id: int | None = None) -> list[Tasks]:
        query = _after(self._query(), request.cursor)
        if deployment_id is not None:
            query = query.filter(Tasks.deploy_id == deployment_id)
        order = (Tasks.created_at.desc(), Tasks.task_id.desc())
        return query.order_by(*order).limit(request.limit + 1).all()

    def find(self, task_id: str) -> Tasks | None:
        return self._query().filter(Tasks.task_id == task_id).first()
