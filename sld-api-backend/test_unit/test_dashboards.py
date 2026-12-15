# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Dashboards: CRUD with squad scoping, chart specs, chart rows, and the insight seed."""

import datetime as dt

import pytest
from pydantic import ValidationError

from src.dashboards.application import dashboards as uc
from src.dashboards.application.chart_data import chart_data, table_of
from src.dashboards.application.dto import ChartDataIn, ChartSpecIo
from src.dashboards.application.insight import INSIGHT_CHARTS, seed_insight
from src.dashboards.domain.charts import (
    ChartError,
    ChartQuery,
    ChartSpec,
    ChartType,
    Fact,
    Grain,
    Metric,
)
from src.dashboards.domain.dashboards import DashboardConflict, Layout, Viewer
from src.dashboards.infrastructure.sql_chart_facts import SqlChartFacts
from src.dashboards.infrastructure.sql_dashboards import SqlCharts, SqlDashboards
from src.deploy.infrastructure.models import Deploy
from src.stacks.infrastructure.models import Stack
from src.tasks.infrastructure.models import CeleryTaskMeta, Tasks

RED = Viewer(1, frozenset({"red"}))
BLUE = Viewer(2, frozenset({"blue"}))
ADMIN = Viewer(3, frozenset(), admin=True)
BAR = ChartSpec(ChartType.BAR, "By squad", ChartQuery(Metric.DEPLOYMENTS, "squad"))
NOW = dt.datetime(2026, 12, 1, 12, 0)


def _stores(db):
    return SqlDashboards(db), SqlCharts(db)


def test_crud_is_scoped_to_squads(v1_db):
    boards, charts = _stores(v1_db)
    red = uc.create_dashboard(boards, RED, "Red board", None)
    assert red.squad == "red"
    with pytest.raises(PermissionError):
        uc.create_dashboard(boards, RED, "Blue board", "blue")
    chart = uc.add_chart(boards, charts, RED, red.id, BAR)
    assert chart.layout == Layout(0, 0, 6, 4)
    assert uc.add_chart(boards, charts, RED, red.id, BAR).layout.y == 4
    assert [b.id for b in uc.list_dashboards(boards, BLUE)] == []
    with pytest.raises(LookupError):
        uc.get_dashboard(boards, BLUE, red.id)
    with pytest.raises(LookupError):
        uc.delete_chart(boards, charts, BLUE, red.id, chart.id)
    renamed = uc.rename_dashboard(boards, ADMIN, red.id, "Renamed")
    assert renamed.name == "Renamed" and len(renamed.charts) == 2
    pie = ChartSpec(ChartType.PIE, "Pie", ChartQuery(Metric.RUNS, "status"))
    assert uc.update_chart(boards, charts, RED, red.id, chart.id, pie).spec == pie
    board = uc.place_charts(boards, charts, RED, red.id, {chart.id: Layout(6, 0, 6, 3)})
    assert next(c for c in board.charts if c.id == chart.id).layout == Layout(6, 0, 6, 3)
    uc.delete_chart(boards, charts, RED, red.id, chart.id)
    uc.delete_dashboard(boards, RED, red.id)
    assert uc.list_dashboards(boards, RED) == []


def test_insight_dashboard_is_seeded_once_and_protected(v1_db):
    boards, charts = _stores(v1_db)
    assert seed_insight(boards, charts) is True
    assert seed_insight(boards, charts) is False
    (insight,) = uc.list_dashboards(boards, RED)
    assert len(uc.get_dashboard(boards, BLUE, insight.id).charts) == len(INSIGHT_CHARTS)
    with pytest.raises(PermissionError):
        uc.add_chart(boards, charts, RED, insight.id, BAR)
    with pytest.raises(DashboardConflict):
        uc.delete_dashboard(boards, ADMIN, insight.id)


@pytest.mark.parametrize(
    ("kind", "dimension", "grain"),
    [
        (ChartType.KPI, "squad", None),
        (ChartType.PIE, None, None),
        (ChartType.PIE, "squad", Grain.DAY),
        (ChartType.LINE, "squad", None),
    ],
)
def test_chart_shapes_are_checked(kind, dimension, grain):
    with pytest.raises(ChartError):
        ChartSpec(kind, "", ChartQuery(Metric.RUNS, dimension, grain))


def test_chart_queries_are_checked():
    with pytest.raises(ChartError):
        ChartQuery(Metric.COST, "status")
    with pytest.raises(ChartError):
        ChartQuery(Metric.COST, grain=Grain.DAY)
    with pytest.raises(ValidationError):
        ChartSpecIo.model_validate({"type": "bar", "query": {"metric": "runs", "sql": "x"}})
    spec = ChartSpecIo.model_validate(
        {"type": "line", "query": {"metric": "failures", "grain": "week"}}
    )
    assert ChartSpecIo.of(spec.to_domain()) == spec


def _fact(day, squad, value=1.0, status="SUCCESS"):
    return Fact(dt.datetime(2026, 11, day), value, {"squad": squad, "status": status})


FACTS = [_fact(2, "red"), _fact(2, "red"), _fact(3, "blue", status="FAILURE"), _fact(9, "red")]


def test_table_by_dimension_and_kpi():
    table = table_of(BAR, FACTS, {})
    assert table.rows == [["red", 3.0], ["blue", 1.0]] and table.category_column == "squad"
    kpi = ChartSpec(ChartType.KPI, "", ChartQuery(Metric.DEPLOYMENTS))
    assert table_of(kpi, FACTS, {"status": ("FAILURE",)}).rows == [["total", 1.0]]


def test_table_over_time_with_groups():
    weekly = ChartSpec(ChartType.LINE, "", ChartQuery(Metric.RUNS, "squad", Grain.WEEK))
    table = table_of(weekly, FACTS, {})
    assert table.group_column == "squad"
    assert table.rows == [
        ["2026-11-02", "blue", 1.0], ["2026-11-02", "red", 2.0], ["2026-11-09", "red", 1.0]
    ]  # fmt: skip
    average = ChartSpec(ChartType.LINE, "", ChartQuery(Metric.APPLY_DURATION, grain=Grain.MONTH))
    facts = [_fact(2, "red", 4.0), _fact(3, "red", 2.0)]
    assert table_of(average, facts, {}).rows == [["2026-11-01", 3.0]]


def test_chart_rows_from_sld_tables_respect_scope(v1_db):
    db = v1_db
    for id_, squad, cost in ((1, "red", {"monthly": 10}), (2, "blue", {"monthly": 7})):
        db.add(
            Deploy(
                id=id_,
                name=f"d{id_}",
                squad=squad,
                username="u",
                stack_name="vpc",
                environment="prod",
                cost=cost,
                created_at=NOW,
            )
        )
        db.add(
            Tasks(
                task_id=f"t{id_}",
                deploy_id=id_,
                username="u",
                squad=squad,
                action="Apply",
                created_at=NOW,
            )
        )
        db.add(CeleryTaskMeta(task_id=f"t{id_}", status="FAILURE" if id_ == 1 else "SUCCESS"))
    db.commit()
    source = SqlChartFacts(db)
    cost = ChartSpec(ChartType.BAR, "", ChartQuery(Metric.COST, "squad"))
    assert chart_data(source, cost, None, NOW).rows == [["red", 10.0], ["blue", 7.0]]
    assert chart_data(source, cost, frozenset({"blue"}), NOW).rows == [["blue", 7.0]]
    status = ChartSpec(ChartType.PIE, "", ChartQuery(Metric.DEPLOYMENTS, "status"))
    assert chart_data(source, status, frozenset({"red"}), NOW).rows == [["FAILURE", 1.0]]
    failures = ChartSpec(ChartType.KPI, "", ChartQuery(Metric.FAILURES))
    assert chart_data(source, failures, None, NOW).rows == [["total", 1.0]]
    engines = ChartSpec(ChartType.PIE, "", ChartQuery(Metric.DEPLOYMENTS, "engine"))
    assert chart_data(source, engines, None, NOW).rows == [["unknown", 2.0]]
    db.add(Stack(stack_name="vpc", iac_type="tofu"))
    db.commit()
    assert chart_data(SqlChartFacts(db), engines, None, NOW).rows == [["tofu", 2.0]]


def test_chart_data_input_limits_filters():
    with pytest.raises(ValidationError):
        ChartDataIn.model_validate({"spec": BAR_IO, "filters": {f"k{i}": ["v"] for i in range(11)}})


BAR_IO = {"type": "bar", "query": {"metric": "deployments", "dimension": "squad"}}
