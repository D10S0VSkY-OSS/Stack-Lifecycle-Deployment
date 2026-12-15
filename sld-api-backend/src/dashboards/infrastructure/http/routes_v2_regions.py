# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/deployment-regions of /api/v2: what the overview's world map draws.

Rows are filtered in SQL by the (project, environment) places the caller reaches, so
the map counts exactly the deployments they may read, environment bindings too. A row
with no region variable falls back to its account's region, then its stack's default."""

from typing import Annotated

from fastapi import APIRouter

from src.dashboards.application.regions import Placed, RegionsOut, by_region, located
from src.dashboards.infrastructure.sql_region_sources import SqlRegionSources
from src.deploy.infrastructure.models import Deploy
from src.deploy.infrastructure.sql_deployments import SqlDeployments
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere

PERMISSION = "deployments:read"
MAX_ROWS = 5_000  # shortcut: newest rows only; group in SQL if workspaces outgrow it

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Dashboards"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires_somewhere(PERMISSION)]


class SqlPlacedDeployments(SqlDeployments):
    def newest(self, limit: int = MAX_ROWS) -> list[Deploy]:
        return self._query().order_by(Deploy.id.desc()).limit(limit).all()


@router.get(
    "/deployment-regions",
    operation_id="list_deployment_regions",
    summary="Deployments you can see, counted by region and provider",
)
def list_deployment_regions(context: Reader, db: DbSession) -> RegionsOut:
    visible = context.visible_places(PERMISSION)
    repo = SqlPlacedDeployments(db, context.workspace_id, visible)
    rows = repo.newest()
    kinds, sources = repo.kinds(rows), SqlRegionSources(db, context.workspace_id)

    def region(row) -> str:
        cloud = kinds[row.id].cloud
        account = sources.account_region(cloud, row.project_id, row.environment_id)
        return located(row.variables, account, sources.stack_region(row.stack_name))

    placed = [
        Placed(row.id, row.name, row.environment, kinds[row.id].cloud, region(row)) for row in rows
    ]
    return by_region(placed)
