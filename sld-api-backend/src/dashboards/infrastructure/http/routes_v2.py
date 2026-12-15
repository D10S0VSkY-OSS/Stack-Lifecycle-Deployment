# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/dashboards of /api/v2: the same use cases as v1, with viewers built
from Casbin. Reads see the projects with dashboards:read (plus everyone's boards); edits
need dashboards:write there; workspace-wide writers also edit the insight board."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from src.dashboards.application import dashboards as uc
from src.dashboards.application.chart_data import chart_data
from src.dashboards.application.dto import (
    ChartDataIn,
    ChartTableOut,
    DashboardCreate,
    DashboardOut,
)
from src.dashboards.domain.charts import ChartError
from src.dashboards.domain.dashboards import DashboardConflict, Viewer
from src.dashboards.infrastructure.sql_chart_facts import SqlChartFacts
from src.dashboards.infrastructure.sql_dashboards import SqlDashboards
from src.deploy.infrastructure.placement import resolve_project
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.domain import errors
from src.shared_kernel.domain.pagination import Page
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure import legacy_rows
from src.tenancy.infrastructure.http.context import requires_somewhere
from src.tenancy.infrastructure.v1_scope import bind_workspace

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Dashboards"],
    responses=error_responses(401, 403, 404, 409, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires_somewhere("dashboards:read")]
Writer = Annotated[WorkspaceContext, requires_somewhere("dashboards:write")]
DashboardRef = Annotated[str, Path(max_length=32, description="dashboard id")]
ChartRef = Annotated[str, Path(max_length=32, description="chart id")]
DOMAIN = {
    LookupError: lambda m: errors.NotFoundError(m),
    PermissionError: lambda m: errors.ForbiddenError(m, "PERMISSION_DENIED"),
    DashboardConflict: lambda m: errors.ConflictError(m, "DASHBOARD_CONFLICT"),
    ChartError: lambda m: errors.ValidationFailedError(m, "BAD_CHART"),
}


@contextmanager
def refusals() -> Iterator[None]:
    try:
        yield
    except tuple(DOMAIN) as error:
        make = next(f for kind, f in DOMAIN.items() if isinstance(error, kind))
        raise make(str(error)) from None


def viewer_of(db, context: WorkspaceContext, permission: str) -> Viewer:
    """Squads standing for exactly the projects the caller reaches; workspace-wide = admin.

    Boards and chart facts are matched by squad, which maps one to one to project_id
    once a slug that is another project's legacy squad is left out (squads_of)."""
    bind_workspace(db, context.workspace_id)  # boards and chart facts read through it
    reach = context.visible_projects(permission)
    if reach is None:
        return Viewer(context.principal.user_id, frozenset(), admin=True)
    squads = legacy_rows.squads_of(db.connection(), context.workspace_id, reach)
    return Viewer(context.principal.user_id, squads)


def _pair(db, context: WorkspaceContext) -> tuple[Viewer, Viewer]:
    return viewer_of(db, context, "dashboards:read"), viewer_of(db, context, "dashboards:write")


@router.get("/dashboards", operation_id="list_dashboards", summary="Dashboards you can see")
def list_dashboards(
    context: Reader, db: DbSession, page: Annotated[PageQuery, Query()]
) -> PageOut[DashboardOut]:
    reader, writer = _pair(db, context)
    request, boards = page.request(), SqlDashboards(db)
    ids = sorted(b.id for b in uc.list_dashboards(boards, reader))
    ids = [i for i in ids if not request.cursor or i > request.cursor][: request.limit + 1]
    found = Page.of(ids, request, key_of=str)
    items = [DashboardOut.of(uc.get_dashboard(boards, reader, i), writer) for i in found.items]
    return PageOut[DashboardOut](items=items, next_cursor=found.next_cursor)


@router.post(
    "/dashboards",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_dashboard",
    summary="Create a dashboard in one of your projects",
)
def create_dashboard(
    data: DashboardCreate, context: Writer, db: DbSession, request: Request, response: Response
) -> DashboardOut:
    writer = viewer_of(db, context, "dashboards:write")
    squad = resolve_project(db, context.workspace_id, data.project)[1] if data.project else None
    with refusals():
        created = uc.create_dashboard(SqlDashboards(db), writer, data.name, squad)
    location = request.url_for("get_dashboard", **request.path_params, dashboard_id=created.id)
    response.headers["Location"] = str(location)
    return DashboardOut.of(created, writer)


@router.post(
    "/dashboards/chart-data",
    operation_id="query_chart_data",
    summary="Rows of a chart spec, computed over the projects you can see",
)
def query_chart_data(data: ChartDataIn, context: Reader, db: DbSession) -> ChartTableOut:
    bind_workspace(db, context.workspace_id)  # chart facts read through it
    # By place, not squad: an environment binding reaches its own environment's rows.
    facts = SqlChartFacts(db, context.visible_places("dashboards:read"))
    extra = {k: tuple(v) for k, v in data.filters.items()}
    with refusals():
        spec = data.spec.to_domain()
        table = chart_data(facts, spec, None, uc.now(), extra)
    return ChartTableOut.of(table)


@router.get(
    "/dashboards/{dashboard_id}", operation_id="get_dashboard", summary="A dashboard and charts"
)
def get_dashboard(dashboard_id: DashboardRef, context: Reader, db: DbSession) -> DashboardOut:
    reader, writer = _pair(db, context)
    with refusals():
        return DashboardOut.of(uc.get_dashboard(SqlDashboards(db), reader, dashboard_id), writer)
