# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Dashboards and charts in SQL."""

from __future__ import annotations

from sqlalchemy.orm import Session

from src.dashboards.application.dashboards import now
from src.dashboards.application.dto import ChartSpecIo
from src.dashboards.domain.charts import ChartSpec
from src.dashboards.domain.dashboards import EVERYONE, Chart, Dashboard, Layout
from src.dashboards.infrastructure.models import DashboardChartRow, DashboardRow


def _spec(stored: dict) -> ChartSpec:
    return ChartSpecIo.model_validate(stored).to_domain()


def _stored(spec: ChartSpec) -> dict:
    return ChartSpecIo.of(spec).model_dump(mode="json", exclude_defaults=True)


def _chart(row: DashboardChartRow) -> Chart:
    return Chart(
        row.id,
        row.dashboard_id,
        _spec(row.spec),
        Layout(**row.layout),
        row.created_by,
        row.created_at,
    )


def _board(row: DashboardRow, charts: tuple[Chart, ...] = ()) -> Dashboard:
    return Dashboard(row.id, row.name, row.squad, row.kind, charts)


class SqlDashboards:
    def __init__(self, db: Session) -> None:
        self._db = db

    def list(self, squads: frozenset[str] | None) -> list[Dashboard]:
        query = self._db.query(DashboardRow)
        if squads is not None:
            query = query.filter(DashboardRow.squad.in_(sorted(squads | {EVERYONE})))
        rows = query.order_by(DashboardRow.created_at, DashboardRow.id).all()
        return [_board(row) for row in rows]

    def get(self, dashboard_id: str) -> Dashboard | None:
        row = self._db.get(DashboardRow, dashboard_id)
        if row is None:
            return None
        charts = (
            self._db.query(DashboardChartRow)
            .filter(DashboardChartRow.dashboard_id == dashboard_id)
            .order_by(DashboardChartRow.created_at, DashboardChartRow.id)
            .all()
        )
        return _board(row, tuple(_chart(c) for c in charts))

    def of_kind(self, kind: str) -> Dashboard | None:
        row = self._db.query(DashboardRow).filter(DashboardRow.kind == kind).first()
        return _board(row) if row else None

    def add(self, board: Dashboard) -> None:
        self._db.add(
            DashboardRow(
                id=board.id, name=board.name, squad=board.squad, kind=board.kind, created_at=now()
            )
        )
        self._db.commit()

    def rename(self, dashboard_id: str, name: str) -> None:
        self._db.query(DashboardRow).filter(DashboardRow.id == dashboard_id).update(
            {DashboardRow.name: name}
        )
        self._db.commit()

    def delete(self, dashboard_id: str) -> None:
        # Charts first: SQLite and MySQL MyISAM do not cascade by themselves.
        self._db.query(DashboardChartRow).filter(
            DashboardChartRow.dashboard_id == dashboard_id
        ).delete()
        self._db.query(DashboardRow).filter(DashboardRow.id == dashboard_id).delete()
        self._db.commit()


class SqlCharts:
    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, chart: Chart) -> None:
        layout = {
            "x": chart.layout.x,
            "y": chart.layout.y,
            "w": chart.layout.w,
            "h": chart.layout.h,
        }
        self._db.add(
            DashboardChartRow(
                id=chart.id,
                dashboard_id=chart.dashboard_id,
                spec=_stored(chart.spec),
                layout=layout,
                created_by=chart.created_by,
                created_at=chart.created_at,
            )
        )
        self._db.commit()

    def update(self, chart_id: str, spec: ChartSpec) -> None:
        self._db.query(DashboardChartRow).filter(DashboardChartRow.id == chart_id).update(
            {DashboardChartRow.spec: _stored(spec)}
        )
        self._db.commit()

    def delete(self, chart_id: str) -> None:
        self._db.query(DashboardChartRow).filter(DashboardChartRow.id == chart_id).delete()
        self._db.commit()

    def place(self, dashboard_id: str, layouts: dict[str, Layout]) -> None:
        rows = (
            self._db.query(DashboardChartRow)
            .filter(DashboardChartRow.dashboard_id == dashboard_id)
            .filter(DashboardChartRow.id.in_(list(layouts)))
            .all()
        )
        for row in rows:
            layout = layouts[row.id]
            row.layout = {"x": layout.x, "y": layout.y, "w": layout.w, "h": layout.h}
        self._db.commit()
