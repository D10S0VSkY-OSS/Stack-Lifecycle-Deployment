# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Finds out how watched tasks ended, with no page open.

It looks at a task as the page does (observe_task), so the cost, the drift and the
message buses of the platform settings also learn it here.
"""

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from src.shared_kernel.domain.clock import utc_now
from src.tasks.application.observe import observe_task
from src.tasks.infrastructure.task_desk import CeleryTaskDesk
from src.webhooks.infrastructure.models import TaskWatch
from src.webhooks.infrastructure.outbox import publish

log = logging.getLogger(__name__)
# A result can expire before it is read; then the task looks queued for ever.
GIVE_UP = timedelta(days=2)
OUTCOMES = {"SUCCESS": "succeeded", "FAILURE": "failed", "REVOKED": "failed"}


def _tell(db: Session, watch: TaskWatch, outcome: str, found) -> None:
    action = watch.event["action"]
    event = watch.event | {
        "event": f"deployment.{action}.{outcome}",
        "status": outcome,
        "timestamp": utc_now().isoformat() + "+00:00",
    }
    publish(db, f"deployment.{outcome}", f"{watch.task_id}:finished", event)
    if outcome == "succeeded" and isinstance(found, dict) and found.get("drift") is True:
        drift = event | {"event": "deployment.drift.detected", "status": "detected"}
        publish(db, "drift.detected", f"{watch.task_id}:drift", drift)


def _settle_one(db: Session, watch_id: int, desk) -> bool:
    """Whether the task had ended; its end is told and the watch dropped."""
    watch = db.get(TaskWatch, watch_id)
    if watch is None:
        return False
    result = observe_task(desk, watch.task_id)["result"]
    outcome = OUTCOMES.get(result["state"])
    if outcome:
        _tell(db, watch, outcome, result["module"])
        db.delete(watch)
    db.commit()
    return bool(outcome)


def settle(db: Session, now: datetime, time_left: Callable[[], bool], desk=None) -> int:
    """Tell the end of every finished task of the session's workspace."""
    desk = desk or CeleryTaskDesk(db)
    told = 0
    for (watch_id,) in db.query(TaskWatch.id).order_by(TaskWatch.id).all():
        if not time_left():
            break
        try:
            told += _settle_one(db, watch_id, desk)
        except Exception:  # one broken result never silences the other tasks
            db.rollback()
            log.exception("webhooks: watched task %s cannot be read", watch_id)
    db.execute(delete(TaskWatch).where(TaskWatch.created_at < now - GIVE_UP))
    db.commit()
    return told
