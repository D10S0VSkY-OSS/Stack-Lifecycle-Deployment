# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Cron rules of a schedule: the expression and its time zone are valid, it fires no more
often than the platform allows, and when it fires next (evaluated in its IANA zone, so
daylight saving is right, and returned as the naive UTC the schedules table stores)."""

import datetime
import os
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from croniter import CroniterBadCronError, croniter

UTC = datetime.UTC
# Minimum allowed gap between two consecutive firings of any recurring schedule.
# 3 hours; lower it only on a test install (SLD_SCHEDULE_MIN_INTERVAL_MIN).
MIN_SCHEDULE_INTERVAL_MIN = int(os.getenv("SLD_SCHEDULE_MIN_INTERVAL_MIN", "180"))


def min_interval_minutes(cron: str) -> float:
    """Smallest gap (in minutes) between consecutive firings of `cron`, sampled
    over the next occurrences from a fixed base time. Returns a large number for
    expressions that never repeat within the sample window."""
    base = datetime.datetime(2024, 1, 1, 0, 0, 0)
    it = croniter(cron, base)
    prev = it.get_next(datetime.datetime)
    smallest = None
    for _ in range(24):
        nxt = it.get_next(datetime.datetime)
        gap = (nxt - prev).total_seconds() / 60.0
        smallest = gap if smallest is None else min(smallest, gap)
        prev = nxt
    return smallest if smallest is not None else 1e9


def enforce_min_interval(cron: str, min_minutes: int = MIN_SCHEDULE_INTERVAL_MIN) -> None:
    """Raise ValueError if `cron` fires more often than every `min_minutes`.
    Empty / non-cron values are ignored (handled by the syntax validator)."""
    cron = (cron or "").strip()
    if not cron or cron.lower() in ("none", "null"):
        return
    if not croniter.is_valid(cron):
        return  # syntax errors are reported by the dedicated validator
    interval = min_interval_minutes(cron)
    if interval < min_minutes - 0.001:
        hours = min_minutes // 60
        every = f"{round(interval)} min" if interval < 120 else f"{round(interval / 60, 1)} h"
        raise ValueError(
            f"Schedule too frequent: '{cron}' fires every {every}, but the minimum "
            f"interval is {min_minutes} minutes (~{hours}h) to avoid overloading the "
            f"platform. Use a less frequent cron, e.g. '0 */{hours} * * *' (every {hours}h) "
            f"or '0 3 * * *' (daily)."
        )


class InvalidCronError(ValueError):
    """The cron expression or the time zone cannot be used."""


def validate_cron(cron: str, timezone: str = "UTC") -> None:
    """Raise InvalidCronError when the cron or the time zone is not valid."""
    try:
        ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise InvalidCronError(f"unknown timezone {timezone!r}") from exc
    try:
        croniter(cron)
    except (CroniterBadCronError, ValueError) as exc:
        raise InvalidCronError(f"invalid cron {cron!r}: {exc}") from exc


def compute_next_fire_at(
    cron: str, timezone: str, *, after: datetime.datetime
) -> datetime.datetime:
    """The next instant after `after` (naive means UTC) that matches cron in timezone."""
    tz = ZoneInfo(timezone)
    base = after if after.tzinfo else after.replace(tzinfo=UTC)
    nxt: datetime.datetime = croniter(cron, base.astimezone(tz)).get_next(datetime.datetime)
    return nxt.astimezone(UTC).replace(tzinfo=None)
