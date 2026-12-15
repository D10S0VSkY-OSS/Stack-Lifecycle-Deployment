# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Deployments of one workspace (v2), keyset by id, newest first."""

from sqlalchemy.orm import Session

from src.deploy.infrastructure.cloud_filter import (
    Kind,
    StackFacts,
    cloud_column,
    engine_column,
    kind_of,
    with_stack,
)
from src.deploy.infrastructure.models import Deploy
from src.shared_kernel.domain.pagination import PageRequest
from src.stacks.infrastructure.models import Stack
from src.tenancy.infrastructure.scoped import ScopedRepository, place_clause


def newest_first(query, column, cursor: str | None):
    """The cursor is the id of the last item seen."""
    if cursor and cursor.isdigit():
        query = query.filter(column < int(cursor))
    return query.order_by(column.desc())


class SqlDeployments(ScopedRepository):
    """`visible`: project ids or (project, environment) places the caller reaches,
    None = every one (workspace-wide)."""

    model = Deploy

    def __init__(self, db: Session, workspace_id, visible: set | None = None) -> None:
        super().__init__(db, workspace_id)
        self._visible = visible

    def _query(self):
        query = super()._query()
        if self._visible is None:
            return query
        return query.filter(place_clause(Deploy.project_id, Deploy.environment_id, self._visible))

    def page(
        self,
        request: PageRequest,
        project_id=None,
        stack=None,
        workflow_run=None,
        cloud=None,
        engine=None,
    ) -> list:
        query = self._query()
        if cloud or engine:
            query = with_stack(query)
        if cloud:
            query = query.filter(cloud_column() == cloud)
        if engine:
            query = query.filter(engine_column() == engine)
        if workflow_run is not None:
            query = query.filter(Deploy.workflow_run_id == workflow_run)
        if project_id is not None:
            query = query.filter(Deploy.project_id == project_id)
        if stack:
            query = query.filter(Deploy.stack_name == stack)
        return newest_first(query, Deploy.id, request.cursor).limit(request.limit + 1).all()

    def kinds(self, rows) -> dict[int, Kind]:
        """Cloud and engine of each deployment (by id), from its stack's name and facts."""
        names = {row.stack_name for row in rows}
        found = self._db.query(Stack.stack_name, Stack.icon, Stack.iac_type).filter(
            Stack.workspace_id == self.workspace_id, Stack.stack_name.in_(names)
        )
        facts = {name: StackFacts(icon, iac_type) for name, icon, iac_type in found}
        return {row.id: kind_of(row.stack_name, facts.get(row.stack_name)) for row in rows}

    def find(self, deployment_id: str) -> Deploy | None:
        if not str(deployment_id).isdigit():
            return None
        return self._query().filter(Deploy.id == int(deployment_id)).first()

    def save(self) -> None:
        self._db.commit()

    def delete(self, row: Deploy) -> None:
        self._db.delete(row)
        self._db.commit()
