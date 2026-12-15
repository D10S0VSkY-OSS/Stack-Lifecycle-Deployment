# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Changes to one v2 dashboard: rename, delete, its charts and their layout."""

from typing import Annotated

from fastapi import APIRouter, Response, status

from src.dashboards.application import dashboards as uc
from src.dashboards.application.dto import (
    ChartOut,
    ChartSpecIo,
    DashboardOut,
    PlacementIn,
    RenameIn,
)
from src.dashboards.infrastructure.http.routes_v2 import (
    ChartRef,
    DashboardRef,
    refusals,
    viewer_of,
)
from src.dashboards.infrastructure.sql_dashboards import SqlCharts, SqlDashboards
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Dashboards"],
    responses=error_responses(401, 403, 404, 409, 422, 503),
)
Writer = Annotated[WorkspaceContext, requires_somewhere("dashboards:write")]


def _writer(db, context):
    return viewer_of(db, context, "dashboards:write")


@router.patch(
    "/dashboards/{dashboard_id}", operation_id="rename_dashboard", summary="Rename a dashboard"
)
def rename_dashboard(
    dashboard_id: DashboardRef, data: RenameIn, context: Writer, db: DbSession
) -> DashboardOut:
    me = _writer(db, context)
    with refusals():
        return DashboardOut.of(
            uc.rename_dashboard(SqlDashboards(db), me, dashboard_id, data.name), me
        )


@router.delete(
    "/dashboards/{dashboard_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_dashboard",
    summary="Delete a dashboard",
)
def delete_dashboard(dashboard_id: DashboardRef, context: Writer, db: DbSession) -> Response:
    with refusals():
        uc.delete_dashboard(SqlDashboards(db), _writer(db, context), dashboard_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/dashboards/{dashboard_id}/charts",
    status_code=status.HTTP_201_CREATED,
    operation_id="add_dashboard_chart",
    summary="Add a chart to a dashboard",
)
def add_dashboard_chart(
    dashboard_id: DashboardRef, data: ChartSpecIo, context: Writer, db: DbSession
) -> ChartOut:
    me = _writer(db, context)
    with refusals():
        spec = data.to_domain()
        chart = uc.add_chart(SqlDashboards(db), SqlCharts(db), me, dashboard_id, spec)
    return ChartOut.of(chart)


@router.put(
    "/dashboards/{dashboard_id}/charts/{chart_id}",
    operation_id="update_dashboard_chart",
    summary="Change a chart",
)
def update_dashboard_chart(
    dashboard_id: DashboardRef,
    chart_id: ChartRef,
    data: ChartSpecIo,
    context: Writer,
    db: DbSession,
) -> ChartOut:
    me = _writer(db, context)
    with refusals():
        spec = data.to_domain()
        chart = uc.update_chart(SqlDashboards(db), SqlCharts(db), me, dashboard_id, chart_id, spec)
    return ChartOut.of(chart)


@router.delete(
    "/dashboards/{dashboard_id}/charts/{chart_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_dashboard_chart",
    summary="Remove a chart",
)
def delete_dashboard_chart(
    dashboard_id: DashboardRef, chart_id: ChartRef, context: Writer, db: DbSession
) -> Response:
    me = _writer(db, context)
    with refusals():
        uc.delete_chart(SqlDashboards(db), SqlCharts(db), me, dashboard_id, chart_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put(
    "/dashboards/{dashboard_id}/layout",
    operation_id="place_dashboard_charts",
    summary="Move and resize the charts of a dashboard",
)
def place_dashboard_charts(
    dashboard_id: DashboardRef, data: PlacementIn, context: Writer, db: DbSession
) -> DashboardOut:
    me = _writer(db, context)
    layouts = {chart_id: layout.to_domain() for chart_id, layout in data.layouts.items()}
    with refusals():
        board = uc.place_charts(SqlDashboards(db), SqlCharts(db), me, dashboard_id, layouts)
    return DashboardOut.of(board, me)
