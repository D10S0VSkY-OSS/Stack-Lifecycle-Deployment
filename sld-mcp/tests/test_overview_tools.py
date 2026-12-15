# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The assistant's Overview tools: read as the caller, checked, returned as actions."""

import asyncio
import os

import pytest

os.environ.setdefault("SLD_SECRET_KEY", "test-secret-key-0123456789abcdef0123456789abcdef")
os.environ.setdefault("SLD_MCP_DELEGATION_KEY", "test-delegation-key")
os.environ.setdefault("SLD_MCP_DB_URL", "sqlite://")

import server  # noqa: E402
from ui import UiError  # noqa: E402


def _chart(id, title, type, x, y, **options):
    spec = {"type": type, "title": title, "query": {"metric": "runs"}, "options": options}
    return {"id": id, "spec": spec, "layout": {"x": x, "y": y, "w": 6, "h": 4}}


BOARD = {
    "kind": "insight",
    "editable": True,
    "charts": [
        _chart("c2", "Estimated monthly cost by stack (USD)", "bar", 0, 4),
        _chart("k1", "Deployments", "kpi", 0, 0),
        _chart("c1", "Runs by action", "bar", 6, 0, color="success"),
        _chart("c0", "Failures over time", "line", 0, 0),
    ],
}
MINE = {"kind": None, "editable": True, "charts": []}
MAP = {"type": "map", "title": "Regions", "query": {"metric": "deployments"}}


@pytest.fixture
def api(monkeypatch):
    calls, boards = [], [MINE, BOARD]

    def fake(method, path, body=None):
        calls.append((method, path, body))
        return {"items": boards} if method == "GET" else {"rows": []}

    monkeypatch.setattr(server, "_api", fake)
    tools = {t.name: t.fn for t in asyncio.run(server.mcp.list_tools())}
    return tools, calls, boards


def test_lists_the_overview_in_reading_order_without_kpis(api):
    tools, _, _ = api
    listed = tools["list_overview_charts"]()
    assert listed["editable"]
    assert [(c["position"], c["id"]) for c in listed["charts"]] == [(1, "c0"), (2, "c1"), (3, "c2")]
    assert listed["charts"][1]["color"] == "success"


def test_add_checks_the_spec_with_the_api_then_returns_the_action(api):
    tools, calls, _ = api
    out = tools["ui_overview_add_chart"](MAP)
    assert out == {"action": "overview_add_chart", "spec": MAP, "title": "Regions"}
    assert calls[-1] == ("POST", "/dashboards/chart-data", {"spec": MAP})
    with pytest.raises(UiError, match="one of"):
        tools["ui_overview_add_chart"]({**MAP, "type": "kpi"})


def test_charts_are_named_by_id_or_title_words(api):
    tools, _, _ = api
    removed = tools["ui_overview_remove_chart"]("cost")
    assert removed == {
        "action": "overview_remove_chart",
        "chart": "c2",
        "title": "Estimated monthly cost by stack (USD)",
    }
    assert tools["ui_overview_move_chart"]("c1", 1)["position"] == 1
    with pytest.raises(UiError, match="no single"):
        tools["ui_overview_remove_chart"]("r")  # matches several titles
    with pytest.raises(UiError, match="no single"):
        tools["ui_overview_remove_chart"]("k1")  # KPIs are not on the Overview
    with pytest.raises(UiError, match="position"):
        tools["ui_overview_move_chart"]("c1", 4)


def test_colours_are_hex_or_theme_tokens(api):
    tools, _, _ = api
    assert tools["ui_overview_color_chart"]("c0", "#22C55E")["color"] == "#22C55E"
    assert tools["ui_overview_color_chart"]("c0", "chart-3")["color"] == "chart-3"
    assert tools["ui_overview_color_chart"]("c0")["color"] is None
    for bad in ("green", "#fff", "red;background:url(x)", "chart-9"):
        with pytest.raises(UiError, match="color"):
            tools["ui_overview_color_chart"]("c0", bad)


def test_a_reader_gets_a_refusal_not_an_action(api):
    tools, _, boards = api
    boards[1] = {**BOARD, "editable": False}
    with pytest.raises(UiError, match="may not change"):
        tools["ui_overview_remove_chart"]("c0")
    boards[1] = MINE
    with pytest.raises(UiError, match="no Overview"):
        tools["list_overview_charts"]()
