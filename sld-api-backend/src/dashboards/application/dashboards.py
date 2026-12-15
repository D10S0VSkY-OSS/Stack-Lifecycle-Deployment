# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Use cases of dashboards and their charts, scoped to what the viewer sees and edits.

Missing and unseen are both LookupError (404); seen but not editable is PermissionError."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from src.dashboards.domain.charts import ChartSpec
from src.dashboards.domain.dashboards import (
    INSIGHT,
    Chart,
    Charts,
    Dashboard,
    DashboardConflict,
    Dashboards,
    Layout,
    Viewer,
)

COLUMNS = 12


def new_id() -> str:
    return uuid.uuid4().hex


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def list_dashboards(boards: Dashboards, viewer: Viewer) -> list[Dashboard]:
    return [b for b in boards.list(viewer.scope()) if viewer.sees(b)]


def get_dashboard(boards: Dashboards, viewer: Viewer, dashboard_id: str) -> Dashboard:
    found = boards.get(dashboard_id)
    if found is None or not viewer.sees(found):
        raise LookupError("dashboard not found")
    return found


def _editable(boards: Dashboards, viewer: Viewer, dashboard_id: str) -> Dashboard:
    found = get_dashboard(boards, viewer, dashboard_id)
    if not viewer.edits(found):
        raise PermissionError("you cannot change this dashboard")
    return found


def create_dashboard(boards: Dashboards, viewer: Viewer, name: str, squad: str | None) -> Dashboard:
    """In one of the viewer's squads (their first by default); admins pick any."""
    chosen = squad or next(iter(sorted(viewer.squads)), None)
    if chosen is None or not (viewer.admin or chosen in viewer.squads):
        raise PermissionError("you can only create dashboards for your squads")
    created = Dashboard(new_id(), name, chosen, None)
    boards.add(created)
    return created


def rename_dashboard(boards: Dashboards, viewer: Viewer, dashboard_id: str, name: str) -> Dashboard:
    _editable(boards, viewer, dashboard_id)
    boards.rename(dashboard_id, name)
    return get_dashboard(boards, viewer, dashboard_id)


def delete_dashboard(boards: Dashboards, viewer: Viewer, dashboard_id: str) -> None:
    found = _editable(boards, viewer, dashboard_id)
    if found.kind == INSIGHT:
        raise DashboardConflict("the insight dashboard cannot be deleted")
    boards.delete(dashboard_id)


def below(board: Dashboard, width: int, height: int) -> Layout:
    bottom = max((c.layout.y + c.layout.h for c in board.charts), default=0)
    return Layout(0, bottom, min(width, COLUMNS), height)


def add_chart(
    boards: Dashboards, charts: Charts, viewer: Viewer, dashboard_id: str, spec: ChartSpec
) -> Chart:
    """New charts go below the others, half width."""
    board = _editable(boards, viewer, dashboard_id)
    chart = Chart(new_id(), board.id, spec, below(board, 6, 4), viewer.user_id, now())
    charts.add(chart)
    return chart


def _chart_of(board: Dashboard, chart_id: str) -> Chart:
    found = next((c for c in board.charts if c.id == chart_id), None)
    if found is None:
        raise LookupError("chart not found")
    return found


def update_chart(
    boards: Dashboards,
    charts: Charts,
    viewer: Viewer,
    dashboard_id: str,
    chart_id: str,
    spec: ChartSpec,
) -> Chart:
    _chart_of(_editable(boards, viewer, dashboard_id), chart_id)
    charts.update(chart_id, spec)
    return _chart_of(get_dashboard(boards, viewer, dashboard_id), chart_id)


def delete_chart(
    boards: Dashboards, charts: Charts, viewer: Viewer, dashboard_id: str, chart_id: str
) -> None:
    _chart_of(_editable(boards, viewer, dashboard_id), chart_id)
    charts.delete(chart_id)


def place_charts(
    boards: Dashboards,
    charts: Charts,
    viewer: Viewer,
    dashboard_id: str,
    layouts: dict[str, Layout],
) -> Dashboard:
    board = _editable(boards, viewer, dashboard_id)
    charts.place(board.id, layouts)
    return get_dashboard(boards, viewer, dashboard_id)
