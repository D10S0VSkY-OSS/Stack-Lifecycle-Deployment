# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Celery beat for schedules: one entry, one dispatcher task (decision 4).

Run from the API image as its own service (single replica; a second one is harmless,
the claim is unique per occurrence):

    celery -A src.scheduler.infrastructure.beat worker -B -Q sld-schedules -c 1

Beat publishes `sld.schedules.dispatch` every SLD_SCHEDULE_TICK_SECONDS on its own
queue, which only this service consumes; the IaC worker never sees it.
"""

import asyncio
import logging
import os
from functools import cache

from config.celery_config import celery_app
from config.database import SessionLocal
from src.composition.models import MODELS  # noqa: F401  the whole mapper registry
from src.identity.infrastructure.authz.access import decider_from_env
from src.scheduler.infrastructure.dispatcher import dispatch_all

log = logging.getLogger(__name__)

TASK = "sld.schedules.dispatch"
QUEUE = os.getenv("SLD_SCHEDULE_QUEUE", "sld-schedules")
TICK_SECONDS = float(os.getenv("SLD_SCHEDULE_TICK_SECONDS", "30"))

celery_app.conf.beat_schedule = {
    "dispatch-schedules": {
        "task": TASK,
        "schedule": TICK_SECONDS,
        # A tick nobody took in time is dropped: the next one sees the same due rows.
        "options": {"queue": QUEUE, "expires": TICK_SECONDS},
    }
}
celery_app.conf.task_routes = {TASK: {"queue": QUEUE}}


@cache
def _access():
    """One decider per process: its policy cache spans ticks."""
    return decider_from_env()


@celery_app.task(name=TASK, ignore_result=True)
def dispatch_schedules() -> dict:
    totals = asyncio.run(dispatch_all(SessionLocal, _access()))
    log.info("schedules tick: %s", totals)
    return totals
