# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Cron math timezone-aware del dispatcher."""

import datetime

import pytest

from src.scheduler.application.cron import (
    InvalidCronError,
    compute_next_fire_at,
    validate_cron,
)


def test_validate_ok():
    validate_cron("0 6 * * 1-5", "Europe/Madrid")


def test_validate_bad_cron():
    with pytest.raises(InvalidCronError):
        validate_cron("not a cron", "UTC")


def test_validate_bad_timezone():
    with pytest.raises(InvalidCronError):
        validate_cron("0 6 * * *", "Madrid/Nowhere")


def test_next_fire_respects_timezone_summer():
    # Viernes 2026-08-28 20:00 UTC; próximo laborable 06:00 Madrid (CEST=UTC+2)
    # es el lunes 31 a las 04:00 UTC.
    after = datetime.datetime(2026, 8, 28, 20, 0)
    nxt = compute_next_fire_at("0 6 * * 1-5", "Europe/Madrid", after=after)
    assert nxt == datetime.datetime(2026, 8, 31, 4, 0)


def test_next_fire_respects_timezone_winter():
    # En invierno (CET=UTC+1), las 06:00 Madrid son las 05:00 UTC.
    after = datetime.datetime(2026, 1, 14, 20, 0)
    nxt = compute_next_fire_at("0 6 * * 1-5", "Europe/Madrid", after=after)
    assert nxt == datetime.datetime(2026, 1, 15, 5, 0)


def test_next_fire_utc_default_naive_roundtrip():
    after = datetime.datetime(2026, 8, 28, 10, 30)
    nxt = compute_next_fire_at("*/15 * * * *", "UTC", after=after)
    assert nxt == datetime.datetime(2026, 8, 28, 10, 45)
    assert nxt.tzinfo is None  # convenio de la tabla: UTC naive
