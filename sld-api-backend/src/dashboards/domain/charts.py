# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What a chart is in SLD: a question over deployments, runs or cost, plus how to draw it."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol


class ChartError(ValueError):
    """A chart that cannot be drawn as asked."""


class ChartType(StrEnum):
    BAR = "bar"
    LINE = "line"
    AREA = "area"
    PIE = "pie"
    TABLE = "table"
    KPI = "kpi"
    MAP = "map"
    """Deployments by region on a world map; drawn from /deployment-regions, not chart rows."""


class Metric(StrEnum):
    DEPLOYMENTS = "deployments"
    RUNS = "runs"
    FAILURES = "failures"
    APPLY_DURATION = "apply_duration"
    COST = "cost"


class Grain(StrEnum):
    DAY = "day"
    WEEK = "week"
    MONTH = "month"


_COMMON = frozenset({"squad", "environment", "stack", "provider", "engine"})
DIMENSIONS: dict[Metric, frozenset[str]] = {
    Metric.DEPLOYMENTS: _COMMON | {"status", "drift"},
    Metric.RUNS: _COMMON | {"status", "action"},
    Metric.FAILURES: _COMMON | {"action"},
    Metric.APPLY_DURATION: _COMMON | {"action"},
    Metric.COST: _COMMON,
}
PERIODS = ("last_7_days", "last_30_days", "last_90_days", "year_to_date", "all_time")


@dataclass(frozen=True)
class ChartQuery:
    metric: Metric
    dimension: str | None = None
    grain: Grain | None = None
    period: str = "last_30_days"
    filters: dict[str, tuple[str, ...]] = field(default_factory=dict)
    limit: int = 10

    def __post_init__(self) -> None:
        allowed = DIMENSIONS[self.metric]
        unknown = {self.dimension, *self.filters} - allowed - {None}
        if unknown:
            raise ChartError(f"{self.metric} cannot be split by {sorted(unknown)}")
        if self.period not in PERIODS:
            raise ChartError(f"unknown period {self.period}")
        if self.metric is Metric.COST and self.grain:
            raise ChartError("cost is a snapshot of current estimates: no grain")


# Shape rules per chart type: (dimension, grain); True = needed, False = refused,
# None = either.
SHAPES: dict[ChartType, tuple[bool | None, bool | None]] = {
    ChartType.KPI: (False, False),
    ChartType.MAP: (False, False),
    ChartType.PIE: (True, False),
    ChartType.LINE: (None, True),
    ChartType.AREA: (None, True),
    ChartType.BAR: (None, None),
    ChartType.TABLE: (None, None),
}


@dataclass(frozen=True)
class ChartSpec:
    type: ChartType
    title: str
    query: ChartQuery
    options: dict[str, Any] = field(default_factory=dict)
    """How to draw it (stacking, orientation…); the DTO validates the keys."""

    def __post_init__(self) -> None:
        dimension, grain = SHAPES[self.type]
        has_dimension, has_grain = self.query.dimension is not None, self.query.grain is not None
        if dimension is not None and dimension != has_dimension:
            raise ChartError(
                f"a {self.type} chart {'needs' if dimension else 'takes no'} dimension"
            )
        if grain is not None and grain != has_grain:
            raise ChartError(f"a {self.type} chart {'needs' if grain else 'takes no'} grain")
        if self.type is ChartType.MAP and self.query.metric is not Metric.DEPLOYMENTS:
            raise ChartError("a map chart shows deployments")


@dataclass(frozen=True)
class Fact:
    """One deployment or run: when, how much, and the labels it can be split by."""

    at: datetime | None
    value: float
    labels: dict[str, str]


@dataclass(frozen=True)
class ChartTable:
    """Long-format rows the web turns into a chart, a table or a CSV."""

    columns: list[str]
    rows: list[list[Any]]
    category_column: str
    value_columns: list[str]
    group_column: str | None = None


class ChartFacts(Protocol):
    def facts(
        self, metric: Metric, since: datetime | None, squads: frozenset[str] | None
    ) -> list[Fact]:
        """Facts of `metric` since a moment, of those squads (None = every squad)."""
        ...
