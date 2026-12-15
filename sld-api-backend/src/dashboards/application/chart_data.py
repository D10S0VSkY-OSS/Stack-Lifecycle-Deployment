# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Rows of a chart: SLD facts filtered, bucketed by time and grouped by one dimension."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from datetime import date, datetime, timedelta

from src.dashboards.domain.charts import (
    ChartFacts,
    ChartSpec,
    ChartTable,
    ChartType,
    Fact,
    Grain,
    Metric,
)

Aggregate = Callable[[list[float]], float]
AGGREGATES: dict[Metric, Aggregate] = {
    Metric.APPLY_DURATION: lambda values: round(sum(values) / len(values), 2),
}
TOTAL: Aggregate = lambda values: round(sum(values), 2)  # noqa: E731

BUCKETS: dict[Grain, Callable[[date], date]] = {
    Grain.DAY: lambda day: day,
    Grain.WEEK: lambda day: day - timedelta(days=day.weekday()),
    Grain.MONTH: lambda day: day.replace(day=1),
}

SINCE: dict[str, Callable[[datetime], datetime | None]] = {
    "last_7_days": lambda now: now - timedelta(days=7),
    "last_30_days": lambda now: now - timedelta(days=30),
    "last_90_days": lambda now: now - timedelta(days=90),
    "year_to_date": lambda now: now.replace(month=1, day=1, hour=0, minute=0, second=0),
    "all_time": lambda now: None,
}


def _matches(fact: Fact, filters: dict[str, tuple[str, ...]]) -> bool:
    return all(fact.labels.get(name) in values for name, values in filters.items())


def _grouped(facts: list[Fact], key: Callable[[Fact], object]) -> dict[object, list[float]]:
    groups: defaultdict[object, list[float]] = defaultdict(list)
    for fact in facts:
        groups[key(fact)].append(fact.value)
    return groups


def _top(facts: list[Fact], dimension: str, limit: int, total: Aggregate) -> list[str]:
    """The dimension's values with the largest totals, at most `limit`."""
    groups = _grouped(facts, lambda f: f.labels.get(dimension) or "unknown")
    ranked = sorted(groups.items(), key=lambda item: (-total(item[1]), str(item[0])))
    return [str(name) for name, _ in ranked[:limit]]


def table_of(spec: ChartSpec, facts: list[Fact], extra: dict[str, tuple[str, ...]]) -> ChartTable:
    query = spec.query
    total = AGGREGATES.get(query.metric, TOTAL)
    kept = [f for f in facts if _matches(f, {**query.filters, **extra})]
    value = query.metric.value
    if spec.type is ChartType.KPI:
        return ChartTable(
            ["total", value],
            [["total", total([f.value for f in kept]) if kept else 0]],
            "total",
            [value],
        )
    if query.grain is None:
        return _by_dimension(kept, query.dimension or "squad", query.limit, total, value)
    return _over_time(kept, query.grain, query.dimension, query.limit, total, value)


def _by_dimension(
    facts: list[Fact], dimension: str, limit: int, total: Aggregate, value: str
) -> ChartTable:
    groups = _grouped(facts, lambda f: f.labels.get(dimension) or "unknown")
    top = _top(facts, dimension, limit, total)
    return ChartTable(
        [dimension, value], [[name, total(groups[name])] for name in top], dimension, [value]
    )


def _over_time(
    facts: list[Fact], grain: Grain, dimension: str | None, limit: int, total: Aggregate, value: str
) -> ChartTable:
    timed = [f for f in facts if f.at is not None]
    bucket = BUCKETS[grain]
    if dimension is None:
        groups = _grouped(timed, lambda f: bucket(f.at.date()))
        rows = [[day.isoformat(), total(groups[day])] for day in sorted(groups)]
        return ChartTable(["period", value], rows, "period", [value])
    top = set(_top(timed, dimension, limit, total))
    shown = [f for f in timed if (f.labels.get(dimension) or "unknown") in top]
    groups = _grouped(shown, lambda f: (bucket(f.at.date()), f.labels.get(dimension) or "unknown"))
    rows = [[day.isoformat(), name, total(groups[(day, name)])] for day, name in sorted(groups)]
    return ChartTable(["period", dimension, value], rows, "period", [value], dimension)


def chart_data(
    source: ChartFacts,
    spec: ChartSpec,
    scope: frozenset[str] | None,
    now: datetime,
    extra: dict[str, tuple[str, ...]] | None = None,
) -> ChartTable:
    """The chart's rows over the squads of `scope` only (None = every squad)."""
    since = SINCE[spec.query.period](now)
    return table_of(spec, source.facts(spec.query.metric, since, scope), extra or {})
