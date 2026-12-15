# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The default insight dashboard, seeded once at startup for everyone."""

from __future__ import annotations

from src.dashboards.application.dashboards import new_id, now
from src.dashboards.domain.charts import ChartQuery, ChartSpec, ChartType, Grain, Metric
from src.dashboards.domain.dashboards import (
    EVERYONE,
    INSIGHT,
    Chart,
    Charts,
    Dashboard,
    Dashboards,
    Layout,
)

INSIGHT_NAME = "Insights"
SYSTEM_USER = 0

INSIGHT_CHARTS: list[tuple[ChartSpec, Layout]] = [
    (
        ChartSpec(ChartType.KPI, "Deployments", ChartQuery(Metric.DEPLOYMENTS, period="all_time")),
        Layout(0, 0, 3, 2),
    ),
    (
        ChartSpec(ChartType.KPI, "Failed runs (30 days)", ChartQuery(Metric.FAILURES)),
        Layout(3, 0, 3, 2),
    ),
    (
        ChartSpec(ChartType.KPI, "Estimated monthly cost (USD)", ChartQuery(Metric.COST)),
        Layout(6, 0, 3, 2),
    ),
    (
        ChartSpec(ChartType.KPI, "Average run (minutes)", ChartQuery(Metric.APPLY_DURATION)),
        Layout(9, 0, 3, 2),
    ),
    (
        ChartSpec(
            ChartType.PIE,
            "Deployments by status",
            ChartQuery(Metric.DEPLOYMENTS, "status", period="all_time"),
        ),
        Layout(0, 2, 4, 4),
    ),
    (
        ChartSpec(
            ChartType.PIE,
            "Deployments by provider",
            ChartQuery(Metric.DEPLOYMENTS, "provider", period="all_time"),
        ),
        Layout(4, 2, 4, 4),
    ),
    (
        ChartSpec(
            ChartType.BAR,
            "Deployments by squad",
            ChartQuery(Metric.DEPLOYMENTS, "squad", period="all_time"),
        ),
        Layout(8, 2, 4, 4),
    ),
    (
        ChartSpec(
            ChartType.LINE, "Failures over time", ChartQuery(Metric.FAILURES, grain=Grain.DAY)
        ),
        Layout(0, 6, 6, 4),
    ),
    (
        ChartSpec(
            ChartType.LINE,
            "Run duration by week (minutes)",
            ChartQuery(Metric.APPLY_DURATION, "action", Grain.WEEK, "last_90_days"),
        ),
        Layout(6, 6, 6, 4),
    ),
    (
        ChartSpec(
            ChartType.BAR,
            "Estimated monthly cost by stack (USD)",
            ChartQuery(Metric.COST, "stack"),
            {"horizontal": True},
        ),
        Layout(0, 10, 12, 4),
    ),
]


def seed_insight(boards: Dashboards, charts: Charts) -> bool:
    """Idempotent: True only when the dashboard did not exist and was created."""
    if boards.of_kind(INSIGHT) is not None:
        return False
    board = Dashboard(new_id(), INSIGHT_NAME, EVERYONE, INSIGHT)
    boards.add(board)
    for spec, layout in INSIGHT_CHARTS:
        charts.add(Chart(new_id(), board.id, spec, layout, SYSTEM_USER, now()))
    return True
