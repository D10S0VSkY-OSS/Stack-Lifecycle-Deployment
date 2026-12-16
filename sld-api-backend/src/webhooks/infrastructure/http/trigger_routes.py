# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/webhook-triggers of /api/v2: addresses that run an action when called.

Making or resuming one needs the action's own permission where its target lives, and the
trigger then acts as that user."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Response, status

from src.activity_logs.infrastructure.recorder import record
from src.scheduler.domain.actions import PERMISSIONS
from src.scheduler.infrastructure.sql_schedules import find_target
from src.shared.security.vault import encrypt
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import NotFoundError
from src.shared_kernel.domain.pagination import Page
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.application.guards import found, require
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure import legacy_rows
from src.tenancy.infrastructure.http.context import requires
from src.tenancy.infrastructure.v1_scope import bind_workspace
from src.webhooks.application.dto import (
    CallOut,
    Switch,
    TriggerCreate,
    TriggerCreated,
    TriggerOut,
)
from src.webhooks.infrastructure.sql_webhooks import SqlCalls, SqlTriggers, new_secret
from src.workflows.application.workflow_access import check_run
from src.workflows.infrastructure.sql_workflows import SqlWorkflows

router = APIRouter(
    prefix="/workspaces/{ws}/webhook-triggers",
    tags=["Webhooks"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires("integrations:read")]
Writer = Annotated[WorkspaceContext, requires("integrations:write")]
TriggerRef = Annotated[str, Path(max_length=20, description="webhook trigger id")]
Paged = Annotated[PageQuery, Query()]


def _repo(db, context: WorkspaceContext) -> SqlTriggers:
    bind_workspace(db, context.workspace_id)  # target lookups reuse the v1 repositories
    return SqlTriggers(db, context.workspace_id)


def _check_may_run(db, context: WorkspaceContext, kind: str, target_id: int, action: str) -> None:
    if kind == "workflow":
        visible = context.visible_projects("workflows:run")
        flow = found(SqlWorkflows(db, context.workspace_id, visible), str(target_id), "workflow")
        connection, ws = db.connection(), context.workspace_id
        check_run(context, flow, action, lambda s: legacy_rows.project_of_squad(connection, ws, s))
        return
    target = find_target(db, "deployment_id", target_id)
    if target is None:
        raise NotFoundError("no such deployment")
    require(context, PERMISSIONS[action], target.project_id, target.environment_id)


@router.get("", operation_id="list_webhook_triggers", summary="Triggers of the workspace")
def list_webhook_triggers(context: Reader, db: DbSession, page: Paged) -> PageOut[TriggerOut]:
    request = page.request()
    rows = _repo(db, context).newest_first(request.cursor, request.limit)
    cut = Page.of(rows, request, lambda r: str(r.id))
    items = [TriggerOut.of(r) for r in cut.items]
    return PageOut[TriggerOut](items=items, next_cursor=cut.next_cursor)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_webhook_trigger",
    summary="An address that runs an action as you; its secret is shown once",
    responses=error_responses(409),
)
def create_webhook_trigger(data: TriggerCreate, context: Writer, db: DbSession) -> TriggerCreated:
    repo = _repo(db, context)
    _check_may_run(db, context, data.target_kind, data.target_id, data.action)
    secret = new_secret()
    row = repo.create(
        **data.model_dump(exclude={"branch"}),
        branch=data.branch or None,
        secret=encrypt(secret),
        enabled=True,
        created_by=context.principal.user_id,
        created_at=utc_now(),
    )
    record(db, context, ["*"], f"Create webhook trigger {row.name}")
    return TriggerCreated(**TriggerOut.of(row).model_dump(), secret=secret)


@router.patch(
    "/{webhook_trigger_id}",
    operation_id="switch_webhook_trigger",
    summary="Pause or resume a trigger; who resumes it becomes its owner",
)
def switch_webhook_trigger(
    webhook_trigger_id: TriggerRef, data: Switch, context: Writer, db: DbSession
) -> TriggerOut:
    row = found(_repo(db, context), webhook_trigger_id, "trigger")
    if data.enabled:
        _check_may_run(db, context, row.target_kind, row.target_id, row.action)
        row.created_by = context.principal.user_id
    row.enabled = data.enabled
    db.commit()
    verb = "Resume" if data.enabled else "Pause"
    record(db, context, ["*"], f"{verb} webhook trigger {row.name}")
    return TriggerOut.of(row)


@router.delete(
    "/{webhook_trigger_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_webhook_trigger",
    summary="Delete a trigger: its address stops working at once",
)
def delete_webhook_trigger(
    webhook_trigger_id: TriggerRef, context: Writer, db: DbSession
) -> Response:
    repo = _repo(db, context)
    row = found(repo, webhook_trigger_id, "trigger")
    name = row.name
    repo.delete(row)
    record(db, context, ["*"], f"Delete webhook trigger {name}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{webhook_trigger_id}/calls",
    operation_id="list_webhook_calls",
    summary="Genuine calls it got, newest first; kept for 30 days",
)
def list_webhook_calls(
    webhook_trigger_id: TriggerRef, context: Reader, db: DbSession, page: Paged
) -> PageOut[CallOut]:
    trigger, request = found(_repo(db, context), webhook_trigger_id, "trigger"), page.request()
    rows = SqlCalls(db, context.workspace_id).of(trigger.id, request)
    cut = Page.of(rows, request, lambda r: str(r.id))
    items = [CallOut.of(r) for r in cut.items]
    return PageOut[CallOut](items=items, next_cursor=cut.next_cursor)
