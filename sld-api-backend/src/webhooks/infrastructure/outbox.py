# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Events are written down first and sent later: a slow or dead receiver never holds a
deployment, and a restart loses nothing."""

import logging

from sqlalchemy.orm import Session

from src.deploy.infrastructure.models import Deploy
from src.shared.eventing.dispatcher import build_event
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.infrastructure.v1_scope import current_workspace
from src.webhooks.infrastructure.models import TaskWatch, Webhook, WebhookDelivery

log = logging.getLogger(__name__)
_ACTIONS = {"poweroff": "power_off", "poweron": "power_on"}


def publish(db: Session, topic: str, key: str, payload: dict) -> int:
    """One pending delivery per webhook that asked for the topic. The caller commits."""
    ours = Webhook.workspace_id == current_workspace(db)  # raises when none is bound
    hooks = db.query(Webhook).filter(ours, Webhook.enabled.is_(True)).all()
    asked = [hook for hook in hooks if topic in hook.topics]
    for hook in asked:
        add_delivery(db, hook, key, payload)
    return len(asked)


def add_delivery(db: Session, hook: Webhook, key: str, payload: dict) -> WebhookDelivery:
    now = utc_now()
    row = WebhookDelivery(
        workspace_id=hook.workspace_id,
        webhook_id=hook.id,
        event_key=key,
        payload=payload,
        status="pending",
        attempts=0,
        next_attempt_at=now,
        created_at=now,
    )
    db.add(row)
    return row


def task_opened(db: Session, task) -> None:
    """A deployment's job was queued: say it started, and watch it. Never raises."""
    try:
        row = db.get(Deploy, task.deploy_id)
        if row is None:
            return
        label = task.action.lower()
        told = {
            "id": row.id,
            "name": row.name,
            "squad": row.squad,
            "environment": row.environment,
            "stack_name": row.stack_name,
        }
        event = build_event(_ACTIONS.get(label, label), "started", told, task.task_id)
        db.add(TaskWatch(task_id=task.task_id, event=event, created_at=utc_now()))
        publish(db, "deployment.started", f"{task.task_id}:started", event)
        db.commit()
    except Exception:  # an event never breaks the deployment it tells about
        db.rollback()
        log.exception("webhooks: task %s is not announced", task.task_id)


def run_finished(db: Session, run) -> None:
    """A workflow run ended; a retry that ends again is another event. Never raises."""
    try:
        status = {"COMPLETED": "succeeded", "FAILED": "failed"}[run.status]
        event = {
            "event": f"workflow.run.{status}",
            "source": "sld",
            "action": run.action,
            "status": status,
            "timestamp": utc_now().isoformat() + "+00:00",
            "workflow_run": {"id": run.id, "workflow_id": run.workflow_id, "squad": run.squad},
        }
        publish(db, "workflow.finished", f"run:{run.id}:{run.updated_at}", event)
        db.commit()
    except Exception:
        db.rollback()
        log.exception("webhooks: workflow run is not announced")
