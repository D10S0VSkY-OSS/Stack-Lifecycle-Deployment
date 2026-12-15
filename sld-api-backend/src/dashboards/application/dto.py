# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""API shapes of dashboards and charts; also how a chart spec is stored."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.dashboards.domain.charts import (
    PERIODS,
    ChartQuery,
    ChartSpec,
    ChartTable,
    ChartType,
    Grain,
    Metric,
)
from src.dashboards.domain.dashboards import Chart, Dashboard, Layout, Viewer

Name = Annotated[str, Field(min_length=1, max_length=80)]
Label = Annotated[str, Field(min_length=1, max_length=100)]
Filters = Annotated[dict[str, Annotated[list[Label], Field(max_length=20)]], Field(max_length=10)]
Period = Literal[PERIODS]  # type: ignore[valid-type]
Closed = ConfigDict(extra="forbid")
THEME_COLORS = ("primary", "accent", "success", "warning", "danger") + tuple(
    f"chart-{n}" for n in range(1, 9)
)
COLOR = rf"^(#[0-9a-fA-F]{{6}}|{'|'.join(THEME_COLORS)})$"


class ChartOptions(BaseModel):
    """Only drawing choices; anything else is refused."""

    model_config = Closed
    stacked: bool = False
    horizontal: bool = False
    show_values: bool = False
    donut: bool = True
    sort: Literal["value_desc", "value_asc", "category"] | None = None
    color: Annotated[str, Field(pattern=COLOR)] | None = None
    """One colour for the chart: `#rrggbb`, or a theme token the web reads per theme."""


class ChartQueryIo(BaseModel):
    model_config = Closed
    metric: Metric
    dimension: Annotated[str, Field(max_length=20)] | None = None
    grain: Grain | None = None
    period: Period = "last_30_days"
    filters: Filters = {}
    limit: Annotated[int, Field(ge=1, le=50)] = 10

    def to_domain(self) -> ChartQuery:
        filters = {k: tuple(v) for k, v in self.filters.items()}
        return ChartQuery(self.metric, self.dimension, self.grain, self.period, filters, self.limit)

    @classmethod
    def of(cls, query: ChartQuery) -> ChartQueryIo:
        return cls(
            metric=query.metric,
            dimension=query.dimension,
            grain=query.grain,
            period=query.period,
            filters={k: list(v) for k, v in query.filters.items()},
            limit=query.limit,
        )


class ChartSpecIo(BaseModel):
    model_config = Closed
    type: ChartType
    title: Annotated[str, Field(max_length=120)] = ""
    query: ChartQueryIo
    options: ChartOptions = ChartOptions()

    def to_domain(self) -> ChartSpec:
        options = self.options.model_dump(mode="json", exclude_defaults=True)
        return ChartSpec(self.type, self.title, self.query.to_domain(), options)

    @classmethod
    def of(cls, spec: ChartSpec) -> ChartSpecIo:
        return cls(
            type=spec.type,
            title=spec.title,
            query=ChartQueryIo.of(spec.query),
            options=ChartOptions.model_validate(spec.options),
        )


class LayoutIo(BaseModel):
    model_config = Closed
    x: Annotated[int, Field(ge=0, le=11)]
    y: Annotated[int, Field(ge=0, le=500)]
    w: Annotated[int, Field(ge=1, le=12)]
    h: Annotated[int, Field(ge=1, le=20)]

    def to_domain(self) -> Layout:
        return Layout(self.x, self.y, self.w, self.h)


class ChartOut(BaseModel):
    id: str
    spec: ChartSpecIo
    layout: LayoutIo

    @classmethod
    def of(cls, chart: Chart) -> ChartOut:
        layout = LayoutIo(x=chart.layout.x, y=chart.layout.y, w=chart.layout.w, h=chart.layout.h)
        return cls(id=chart.id, spec=ChartSpecIo.of(chart.spec), layout=layout)


class DashboardOut(BaseModel):
    id: str
    name: str
    squad: str
    kind: str | None
    editable: bool
    charts: list[ChartOut]

    @classmethod
    def of(cls, board: Dashboard, viewer: Viewer) -> DashboardOut:
        return cls(
            id=board.id,
            name=board.name,
            squad=board.squad,
            kind=board.kind,
            editable=viewer.edits(board),
            charts=[ChartOut.of(c) for c in board.charts],
        )


class RenameIn(BaseModel):
    model_config = Closed
    name: Name


class PlacementIn(BaseModel):
    model_config = Closed
    layouts: Annotated[dict[str, LayoutIo], Field(max_length=60)]


class ChartDataIn(BaseModel):
    """A chart to answer, with the dashboard's filters on top of its own."""

    model_config = Closed
    spec: ChartSpecIo
    filters: Filters = {}


class ChartTableOut(BaseModel):
    columns: list[str]
    rows: list[list[Any]]
    category_column: str
    value_columns: list[str]
    group_column: str | None

    @classmethod
    def of(cls, table: ChartTable) -> ChartTableOut:
        return cls(
            columns=table.columns,
            rows=table.rows,
            category_column=table.category_column,
            value_columns=table.value_columns,
            group_column=table.group_column,
        )


class DashboardCreate(BaseModel):
    """v2: the project (id or slug) it belongs to; default: your first one."""

    model_config = Closed
    name: Name
    project: str | None = Field(default=None, max_length=64)
