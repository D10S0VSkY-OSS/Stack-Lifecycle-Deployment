# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""One pass over every active workspace: tell what ended, move workflows on, send what is due.

It shares its process with the schedules, so a pass has a time budget and the
workspaces take turns at being first.
"""

import asyncio
import logging
import random
import time
from collections import Counter
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from src.scheduler.infrastructure.dispatcher import active_workspaces
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.infrastructure.v1_scope import bind_workspace
from src.webhooks.infrastructure import delivery, watcher
from src.webhooks.infrastructure.models import WebhookCall, WebhookDelivery
from src.workflows.infrastructure.advancer import advance_all

log = logging.getLogger(__name__)
BUDGET_SECONDS = 10
KEEP_DAYS = 30


def _forget_old(db: Session, now) -> int:
    old = now - timedelta(days=KEEP_DAYS)
    sent = delete(WebhookDelivery).where(WebhookDelivery.status != "pending")
    gone = db.execute(sent.where(WebhookDelivery.created_at < old)).rowcount
    gone += db.execute(delete(WebhookCall).where(WebhookCall.created_at < old)).rowcount
    db.commit()
    return gone


def run_pass(session_factory: Callable[[], Session], decider, clock=time.monotonic) -> dict:
    end = clock() + BUDGET_SECONDS
    tally = Counter()

    def time_left() -> bool:
        return clock() < end

    def move(db: Session, workspace_id) -> int:
        policy = decider.policy(db, workspace_id)
        return asyncio.run(advance_all(db, policy, utc_now(), time_left))

    steps = {
        "told": lambda db, _ws: watcher.settle(db, utc_now(), time_left),
        "moved": move,
        "sent": lambda db, _ws: delivery.deliver_due(db, utc_now(), time_left),
        "forgotten": lambda db, _ws: _forget_old(db, utc_now()),
    }
    workspaces = active_workspaces(session_factory)
    random.shuffle(workspaces)  # nosec B311: fairness, not secrecy
    for workspace_id in workspaces:
        for name, step in steps.items():
            if not time_left():
                return dict(tally)
            with session_factory() as db:
                try:
                    bind_workspace(db, workspace_id)
                    tally[name] += step(db, workspace_id)
                except Exception:  # a broken step or workspace never stops the others
                    log.exception("webhooks: %s failed in workspace %s", name, workspace_id)
                    tally["failed"] += 1
    return dict(tally)
