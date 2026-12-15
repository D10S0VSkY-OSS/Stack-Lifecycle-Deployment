# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The Overview's charts, changed by the assistant: checked here, saved by the web.

The Overview is the workspace's insight dashboard, the board the home page shows. A
tool reads it as the caller (delegated reads only), checks the request and returns an
action; the web runs it live with the person's own session through the v2 API, which
decides (dashboards:write over the whole workspace) and refreshes the open page."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from ui import UiError, check_spec

OVERVIEW_KIND = "insight"
# KPIs are left off the Overview: its KPI row already shows the headline numbers.
CHART_TYPES = ("bar", "line", "area", "pie", "table", "map")
THEME_COLORS = ("primary", "accent", "success", "warning", "danger") + tuple(
    f"chart-{n}" for n in range(1, 9)
)
COLOR = re.compile(rf"^(#[0-9a-fA-F]{{6}}|{'|'.join(THEME_COLORS)})$")
MAX_REF = 120

Board = dict[str, Any]


def overview(boards: list[Board]) -> Board:
    found = next((b for b in boards if b.get("kind") == OVERVIEW_KIND), None)
    if found is None:
        raise UiError("this workspace has no Overview board")
    return found


def shown(board: Board) -> list[dict]:
    """The charts in reading order (top to bottom, left to right), as the home page."""
    charts = [c for c in board.get("charts", []) if c["spec"]["type"] != "kpi"]
    return sorted(charts, key=lambda c: (c["layout"]["y"], c["layout"]["x"]))


def summary(board: Board) -> dict:
    return {
        "editable": bool(board.get("editable")),
        "charts": [
            {
                "id": chart["id"],
                "position": index,
                "title": chart["spec"].get("title", ""),
                "type": chart["spec"]["type"],
                "color": chart["spec"].get("options", {}).get("color"),
            }
            for index, chart in enumerate(shown(board), start=1)
        ],
    }


def _editable(board: Board) -> Board:
    if not board.get("editable"):
        raise UiError("you may not change the Overview (it needs dashboards:write everywhere)")
    return board


def pick_chart(board: Board, ref: str) -> dict:
    """The one shown chart with that id, or whose title contains the words."""
    wanted = (ref or "").strip().lower()
    if not 0 < len(wanted) <= MAX_REF:
        raise UiError(f"name the chart by id or title words (1-{MAX_REF} characters)")
    charts = shown(board)
    found = [c for c in charts if c["id"] == ref] or [
        c for c in charts if wanted in c["spec"].get("title", "").lower()
    ]
    if len(found) != 1:
        raise UiError("no single Overview chart matches; call list_overview_charts first")
    return found[0]


def _change(action: str, chart: dict, **extra: Any) -> dict:
    return {
        "action": action,
        "chart": chart["id"],
        "title": chart["spec"].get("title", ""),
        **extra,
    }


def add_chart(board: Board, spec: dict, check: Callable[[dict], object]) -> dict:
    """`check` runs the spec through the API (the same rules the save will meet)."""
    _editable(board)
    check_spec(spec)
    if spec.get("type") not in CHART_TYPES:
        raise UiError(f"an Overview chart is one of {', '.join(CHART_TYPES)}")
    check(spec)
    return {"action": "overview_add_chart", "spec": spec, "title": spec.get("title", "")}


def remove_chart(board: Board, ref: str) -> dict:
    return _change("overview_remove_chart", pick_chart(_editable(board), ref))


def move_chart(board: Board, ref: str, position: int) -> dict:
    chart = pick_chart(_editable(board), ref)
    if not 1 <= position <= len(shown(board)):
        raise UiError(f"position is 1-{len(shown(board))}")
    return _change("overview_move_chart", chart, position=position)


def color_chart(board: Board, ref: str, color: str | None) -> dict:
    chart = pick_chart(_editable(board), ref)
    if color is not None and not COLOR.match(color):
        raise UiError(f"color is #rrggbb or one of {', '.join(THEME_COLORS)}; none resets it")
    return _change("overview_color_chart", chart, color=color)
