# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Sends what is due of one workspace: each delivery is claimed, sent and recorded."""

import json
import logging
import time
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import update
from sqlalchemy.orm import Session

from src.integrations.infrastructure.safe_http import UnsafeEndpoint
from src.shared.security.vault import decrypt
from src.webhooks.domain.destination import Message, NotDelivered
from src.webhooks.domain.signature import signature
from src.webhooks.domain.template import rendered
from src.webhooks.domain.topics import retry_after
from src.webhooks.infrastructure.destinations import DESTINATIONS
from src.webhooks.infrastructure.models import Webhook, WebhookDelivery

log = logging.getLogger(__name__)
BATCH = 50
# Longer than any send: if the sender dies half way, the delivery is due again.
CLAIM = timedelta(minutes=1)


def send_to(kind: str, config: dict, message: Message) -> int | None:
    return DESTINATIONS[kind].send(config, message)


def _claim(db: Session, delivery_id: int, now: datetime) -> bool:
    taken = db.execute(
        update(WebhookDelivery)
        .where(
            WebhookDelivery.id == delivery_id,
            WebhookDelivery.status == "pending",
            WebhookDelivery.next_attempt_at <= now,
        )
        .values(next_attempt_at=now + CLAIM)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    return taken.rowcount == 1


def _send(hook: Webhook, row: WebhookDelivery, send: Callable) -> tuple[int | None, str | None]:
    """(HTTP status, why it failed). Whatever a provider's library raises is a failed
    attempt; its text can hold an address or a credential, so only its kind is kept."""
    try:
        template = decrypt(hook.template) if hook.template else None
        body, stamp = rendered(template, row.payload), str(int(time.time()))
        signed = signature(decrypt(hook.secret), stamp, body) if hook.secret else None
        message = Message(body, row.payload["event"], str(row.id), stamp, signed)
        status = send(hook.kind, json.loads(decrypt(hook.config)), message)
    except (UnsafeEndpoint, NotDelivered) as refused:
        return None, str(refused)[:200]
    except Exception as failed:
        log.warning("webhooks: delivery %s failed: %s", row.id, type(failed).__name__)
        return None, type(failed).__name__
    if status is None or 200 <= status < 300:
        return status, None
    return status, f"the receiver answered {status}"


def _record(row: WebhookDelivery, status: int | None, error: str | None, now: datetime) -> None:
    row.attempts += 1
    row.response_status, row.error = status, error
    wait = retry_after(row.attempts) if error else None
    row.next_attempt_at = now + wait if wait else None
    if not wait:
        row.status = "failed" if error else "delivered"


def deliver_due(db: Session, now: datetime, time_left: Callable[[], bool], send=send_to) -> int:
    """Until nothing is due or the pass runs out of time. A webhook that just failed
    waits for the next pass, so one dead receiver cannot spend all of it."""
    due = (
        db.query(WebhookDelivery.id, WebhookDelivery.webhook_id)
        .join(Webhook, Webhook.id == WebhookDelivery.webhook_id)
        .filter(
            Webhook.enabled.is_(True),
            WebhookDelivery.status == "pending",
            WebhookDelivery.next_attempt_at <= now,
        )
        .order_by(WebhookDelivery.next_attempt_at, WebhookDelivery.id)
        .limit(BATCH)
        .all()
    )
    sent, failing = 0, set()
    for delivery_id, webhook_id in due:
        if not time_left():
            break
        if webhook_id in failing or not _claim(db, delivery_id, now):
            continue
        row, hook = db.get(WebhookDelivery, delivery_id), db.get(Webhook, webhook_id)
        if row is None or hook is None:
            continue
        status, error = _send(hook, row, send)
        _record(row, status, error, now)
        db.commit()
        sent += 1
        if error:
            failing.add(webhook_id)
    return sent
