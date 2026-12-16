# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/webhooks of /api/v2: who the platform tells, and what it sent."""

import json
import uuid
from typing import Annotated

from fastapi import APIRouter, Path, Query, Response, status

from src.activity_logs.infrastructure.recorder import record
from src.integrations.infrastructure.safe_http import UnsafeEndpoint
from src.shared.security.vault import decrypt, encrypt
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import NotFoundError, ValidationFailedError
from src.shared_kernel.domain.pagination import Page
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.application.guards import found
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires
from src.webhooks.application.dto import (
    DeliveryOut,
    Switch,
    WebhookCreate,
    WebhookCreated,
    WebhookOut,
)
from src.webhooks.domain.topics import PING
from src.webhooks.infrastructure.destinations import DESTINATIONS
from src.webhooks.infrastructure.outbox import add_delivery
from src.webhooks.infrastructure.sql_webhooks import SqlDeliveries, SqlWebhooks, new_secret

router = APIRouter(
    prefix="/workspaces/{ws}/webhooks",
    tags=["Webhooks"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires("integrations:read")]
Writer = Annotated[WorkspaceContext, requires("integrations:write")]
WebhookRef = Annotated[str, Path(max_length=20, description="webhook id")]
DeliveryRef = Annotated[str, Path(max_length=20, description="delivery id")]
Paged = Annotated[PageQuery, Query()]


def _out(row) -> WebhookOut:
    return WebhookOut.of(row, DESTINATIONS[row.kind].target(json.loads(decrypt(row.config))))


def _hook(db, context: WorkspaceContext, webhook_id: str):
    return found(SqlWebhooks(db, context.workspace_id), webhook_id, "webhook")


def _send(db, hook, key: str, payload: dict) -> DeliveryOut:
    row = add_delivery(db, hook, key, payload)
    db.commit()
    return DeliveryOut.of(row)


@router.get("", operation_id="list_webhooks", summary="Webhooks of the workspace")
def list_webhooks(context: Reader, db: DbSession, page: Paged) -> PageOut[WebhookOut]:
    request = page.request()
    rows = SqlWebhooks(db, context.workspace_id).newest_first(request.cursor, request.limit)
    cut = Page.of(rows, request, lambda r: str(r.id))
    return PageOut[WebhookOut](items=[_out(r) for r in cut.items], next_cursor=cut.next_cursor)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_webhook",
    summary="Send events to a webhook, Kafka, Pub/Sub, Event Hubs or EventBridge",
    responses=error_responses(409),
)
def create_webhook(data: WebhookCreate, context: Writer, db: DbSession) -> WebhookCreated:
    kind, config = data.destination.kind, data.destination.model_dump(exclude={"kind"})
    try:
        DESTINATIONS[kind].check(config)
    except UnsafeEndpoint as refused:
        raise ValidationFailedError(str(refused), "UNSAFE_URL") from None
    secret = new_secret() if kind == "webhook" else None
    row = SqlWebhooks(db, context.workspace_id).create(
        name=data.name,
        kind=kind,
        config=encrypt(json.dumps(config)),
        secret=encrypt(secret) if secret else None,
        template=encrypt(data.template) if data.template else None,
        topics=sorted(set(data.topics)),
        enabled=True,
        created_at=utc_now(),
    )
    record(db, context, ["*"], f"Create webhook {row.name}")
    return WebhookCreated(**_out(row).model_dump(), secret=secret)


@router.patch("/{webhook_id}", operation_id="switch_webhook", summary="Pause or resume a webhook")
def switch_webhook(
    webhook_id: WebhookRef, data: Switch, context: Writer, db: DbSession
) -> WebhookOut:
    row = _hook(db, context, webhook_id)
    row.enabled = data.enabled
    db.commit()
    record(db, context, ["*"], f"{'Resume' if data.enabled else 'Pause'} webhook {row.name}")
    return _out(row)


@router.delete(
    "/{webhook_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_webhook",
    summary="Delete a webhook and its history",
)
def delete_webhook(webhook_id: WebhookRef, context: Writer, db: DbSession) -> Response:
    row = _hook(db, context, webhook_id)
    name = row.name
    SqlWebhooks(db, context.workspace_id).delete(row)
    record(db, context, ["*"], f"Delete webhook {name}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{webhook_id}/deliveries",
    operation_id="list_webhook_deliveries",
    summary="What was sent, newest first; kept for 30 days",
)
def list_webhook_deliveries(
    webhook_id: WebhookRef, context: Reader, db: DbSession, page: Paged
) -> PageOut[DeliveryOut]:
    hook, request = _hook(db, context, webhook_id), page.request()
    rows = SqlDeliveries(db, context.workspace_id).of(hook.id, request)
    cut = Page.of(rows, request, lambda r: str(r.id))
    items = [DeliveryOut.of(r) for r in cut.items]
    return PageOut[DeliveryOut](items=items, next_cursor=cut.next_cursor)


@router.post(
    "/{webhook_id}/tests",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="test_webhook",
    summary="Queue a test event for this webhook",
)
def test_webhook(webhook_id: WebhookRef, context: Writer, db: DbSession) -> DeliveryOut:
    hook = _hook(db, context, webhook_id)
    payload = {"event": PING, "source": "sld", "timestamp": utc_now().isoformat() + "+00:00"}
    return _send(db, hook, f"test:{uuid.uuid4()}", payload)


@router.post(
    "/{webhook_id}/deliveries/{delivery_id}/redeliveries",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="redeliver_webhook",
    summary="Queue the same event again",
)
def redeliver_webhook(
    webhook_id: WebhookRef, delivery_id: DeliveryRef, context: Writer, db: DbSession
) -> DeliveryOut:
    hook = _hook(db, context, webhook_id)
    sent = found(SqlDeliveries(db, context.workspace_id), delivery_id, "delivery")
    if sent.webhook_id != hook.id:
        raise NotFoundError("no such delivery")
    return _send(db, hook, f"again:{uuid.uuid4()}", sent.payload)
