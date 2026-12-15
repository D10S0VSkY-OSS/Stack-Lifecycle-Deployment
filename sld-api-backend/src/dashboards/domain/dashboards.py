# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Dashboards of a squad and the charts placed on them."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from src.dashboards.domain.charts import ChartSpec

INSIGHT = "insight"
"""The default dashboard everyone sees; only admins change it, nobody deletes it."""
EVERYONE = "*"


class DashboardConflict(Exception):
    """The change would break a rule, like deleting the insight dashboard."""


@dataclass(frozen=True)
class Layout:
    x: int
    y: int
    w: int
    h: int


@dataclass(frozen=True)
class Chart:
    id: str
    dashboard_id: str
    spec: ChartSpec
    layout: Layout
    created_by: int
    created_at: datetime


@dataclass(frozen=True)
class Dashboard:
    id: str
    name: str
    squad: str
    kind: str | None
    charts: tuple[Chart, ...] = ()


@dataclass(frozen=True)
class Viewer:
    """Who looks: their user id, squads and whether they are an admin."""

    user_id: int
    squads: frozenset[str]
    admin: bool = False

    def sees(self, board: Dashboard) -> bool:
        return self.admin or EVERYONE in self.squads or board.squad in self.squads | {EVERYONE}

    def edits(self, board: Dashboard) -> bool:
        return self.admin or (board.kind != INSIGHT and board.squad in self.squads)

    def scope(self) -> frozenset[str] | None:
        """Squads whose data charts may show; None = every squad."""
        return None if self.admin or EVERYONE in self.squads else self.squads


class Dashboards(Protocol):
    def list(self, squads: frozenset[str] | None) -> list[Dashboard]:
        """Without charts; of those squads plus everyone's (None = all)."""
        ...

    def get(self, dashboard_id: str) -> Dashboard | None:
        """With its charts."""
        ...

    def of_kind(self, kind: str) -> Dashboard | None: ...

    def add(self, board: Dashboard) -> None: ...

    def rename(self, dashboard_id: str, name: str) -> None: ...

    def delete(self, dashboard_id: str) -> None: ...


class Charts(Protocol):
    def add(self, chart: Chart) -> None: ...

    def update(self, chart_id: str, spec: ChartSpec) -> None: ...

    def delete(self, chart_id: str) -> None: ...

    def place(self, dashboard_id: str, layouts: dict[str, Layout]) -> None:
        """Move and resize charts of one dashboard; ids from elsewhere are ignored."""
        ...
