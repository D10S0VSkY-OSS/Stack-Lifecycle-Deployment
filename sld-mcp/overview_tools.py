# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""MCP tools over the Overview's charts (logic in overview_actions)."""

from __future__ import annotations

from collections.abc import Callable

from fastmcp import FastMCP

import overview_actions as actions

Api = Callable[..., object]
DASHBOARDS = "/dashboards"  # of the caller's workspace in /api/v2 (server._api)
CHART_DATA = "/dashboards/chart-data"


def register(mcp: FastMCP, api: Api) -> None:
    def board() -> dict:
        return actions.overview(api("GET", DASHBOARDS)["items"])

    @mcp.tool
    def list_overview_charts() -> dict:
        """The charts of the Overview (the home page's board) in reading order, with id,
        position, title, type and colour, and whether you may change it."""
        return actions.summary(board())

    @mcp.tool
    def ui_overview_add_chart(spec: dict) -> dict:
        """Add a chart to the Overview for the person ("añade una gráfica de… a la
        home"). `spec` is the ui_propose_chart spec; type bar, line, area, pie, table or
        map (map: {"type": "map", "title": ..., "query": {"metric": "deployments"}}, the
        deployments by region on a world map). Optional "options": {"color": ...}."""
        return actions.add_chart(board(), spec, lambda s: api("POST", CHART_DATA, {"spec": s}))

    @mcp.tool
    def ui_overview_remove_chart(chart: str) -> dict:
        """Remove an Overview chart: `chart` is its id or words of its title. The person
        confirms it in the chat before anything is removed; say so."""
        return actions.remove_chart(board(), chart)

    @mcp.tool
    def ui_overview_move_chart(chart: str, position: int) -> dict:
        """Move an Overview chart to `position` (1 = first) in reading order."""
        return actions.move_chart(board(), chart, position)

    @mcp.tool
    def ui_overview_color_chart(chart: str, color: str | None = None) -> dict:
        """Recolour an Overview chart: `color` is #rrggbb or a theme colour (primary,
        accent, success = green, warning = orange, danger = red, chart-1..chart-8);
        none goes back to the default. Theme colours follow light and dark."""
        return actions.color_chart(board(), chart, color)
