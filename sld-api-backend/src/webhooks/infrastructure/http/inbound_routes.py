# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""POST /hooks/{workspace}/{trigger}: the only public write of the webhooks.

Until the secret is checked nothing is written and every failure is the same 401, so an
outsider learns nothing and cannot spend the limit of the real sender.
"""

import logging
import time
import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request, Response, status
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from src.scheduler.infrastructure.runner import ScheduleRefused, refusal_of
from src.shared.security.vault import decrypt
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import ConflictError, DomainError, UnauthenticatedError
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import ACTIVE
from src.tenancy.infrastructure.models import WorkspaceRow
from src.tenancy.infrastructure.v1_scope import bind_workspace
from src.webhooks.application.dto import HookAnswer
from src.webhooks.domain import call as incoming
from src.webhooks.domain.signature import genuine
from src.webhooks.infrastructure.launcher import launch
from src.webhooks.infrastructure.models import WebhookCall, WebhookTrigger

log = logging.getLogger(__name__)
PATH = "/hooks/{workspace_id}/{trigger_id}"
PUBLIC = {("POST", PATH): "outside systems call it; the handler checks the trigger's secret"}
MAX_BODY = 256 * 1024
PER_MINUTE = 30

router = APIRouter(tags=["Webhooks"], responses=error_responses(401, 409, 413, 422, 429, 503))


async def _body(request: Request) -> bytes:
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY:
            raise HTTPException(413, "the body is too large")
    return body


def _trigger(db, workspace_id: uuid.UUID, trigger_id: int, headers, body: bytes) -> WebhookTrigger:
    bind_workspace(db, workspace_id)
    workspace = db.get(WorkspaceRow, workspace_id)
    row = db.query(WebhookTrigger).filter(WebhookTrigger.id == trigger_id).first()
    known = workspace is not None and workspace.status == ACTIVE and row is not None
    if not (known and row.enabled and genuine(decrypt(row.secret), headers, body, time.time())):
        raise UnauthenticatedError("not a valid webhook call")
    return row


def _check_rate(db, trigger_id: int) -> None:
    since = utc_now() - timedelta(minutes=1)
    recent = db.query(WebhookCall).filter(
        WebhookCall.trigger_id == trigger_id, WebhookCall.created_at > since
    )
    if recent.count() >= PER_MINUTE:
        raise HTTPException(429, "too many calls, wait a minute", headers={"Retry-After": "60"})


def _open(db, trigger: WebhookTrigger, key: str | None) -> WebhookCall | None:
    """None: that call was already taken."""
    row = WebhookCall(trigger_id=trigger.id, call_key=key, status="running", created_at=utc_now())
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return None
    return row


def _close(db, call_id: int, outcome: str, detail: str | None = None, ref: str | None = None):
    row = db.get(WebhookCall, call_id)
    row.status, row.detail, row.ref = outcome, detail, ref
    if outcome == "refused":
        row.call_key = None  # the sender may try the same call again
    db.commit()


@router.post(
    PATH,
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="receive_webhook",
    summary="Run a trigger's action; send its secret or a signature made with it",
)
async def receive_webhook(
    workspace_id: Annotated[uuid.UUID, Path(description="workspace id")],
    trigger_id: Annotated[int, Path(ge=1, le=2**31 - 1, description="webhook trigger id")],
    request: Request,
    response: Response,
    db: DbSession,
) -> HookAnswer:
    body = await _body(request)
    trigger = await run_in_threadpool(_trigger, db, workspace_id, trigger_id, request.headers, body)
    _check_rate(db, trigger.id)
    call = _open(db, trigger, incoming.call_id(request.headers))
    if call is None:
        response.status_code = status.HTTP_200_OK
        return HookAnswer(id="", status="duplicate")
    call_id, payload = call.id, incoming.parsed(body)
    if reason := incoming.ignored_because(request.headers, payload, trigger.branch):
        _close(db, call_id, "ignored", reason)
        return HookAnswer(id=str(call_id), status="ignored")
    try:
        policy = request.app.state.access.policy(db, workspace_id)
        variables = incoming.variables_of(payload, trigger.variables or [])
        ref = await launch(db, trigger, policy, variables)
    except Exception as error:
        db.rollback()
        expected = isinstance(error, ScheduleRefused | HTTPException | DomainError)
        if not expected:
            log.exception("webhook trigger %s failed", trigger_id)
        _close(db, call_id, "refused", refusal_of(error) if expected else "INTERNAL_ERROR")
        raise ConflictError("refused; see the trigger's history", "WEBHOOK_REFUSED") from None
    _close(db, call_id, "accepted", ref=ref)
    return HookAnswer(id=str(call_id), status="accepted")
