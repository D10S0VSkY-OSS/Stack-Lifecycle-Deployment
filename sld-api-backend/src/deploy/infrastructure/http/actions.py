# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Runs of a deployment as sub-resources: plans, applies, destroys, drifts, power offs and
ons, approvals.

Each needs an Idempotency-Key. A run passes the gates a scheduled one does, as the
caller: Casbin at the deployment's project and environment (API-key cap included),
protection, approval, the deploy lock (owner token) and OPA admission on the way to
the queue; an enforced apply gate also applies to applies.
"""

from types import SimpleNamespace
from typing import Annotated

from fastapi import APIRouter, Header, Request, status
from fastapi.responses import JSONResponse

from src.activity_logs.infrastructure.recorder import record
from src.deploy.application import deployments as use_cases
from src.deploy.application.apply_gate import check_apply_gate
from src.deploy.application.dto import ApprovalCreate, DeploymentOut, JobOut
from src.deploy.infrastructure.apply_gate import SqlApplyGate
from src.deploy.infrastructure.http.routes import DeploymentRef, scoped
from src.scheduler.domain.actions import PERMISSIONS
from src.scheduler.infrastructure.http.manual_run import gate_as_caller
from src.scheduler.infrastructure.runner import (
    dispatch_action,
    keep_sent_locks,
    release_unsent_locks,
)
from src.shared_kernel.application.idempotency import Answer, Slot, fingerprint, once
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Deployments"],
    responses=error_responses(401, 403, 404, 409, 422, 503),
)
IdempotencyKey = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=8, max_length=200, description="one per intent"),
]


async def _queue(db, context: WorkspaceContext, row, action: str) -> JobOut:
    use_cases.require(context, PERMISSIONS[action], row.project_id, row.environment_id)
    if action == "apply":
        approver = context.allows("deployments:approve", row.project_id, row.environment_id)
        check_apply_gate(SqlApplyGate(db), row.stack_name, row.squad, approver)
    run = SimpleNamespace(target_kind="deploy", action=action, target_id=row.id, deploy_id=row.id)
    gate_as_caller(db, context, run)
    try:
        item = {"target_kind": "deploy", "action": action, "target_id": row.id}
        task_id = await dispatch_action(db, item, context.principal.username)
    except Exception:
        release_unsent_locks(db)
        raise
    keep_sent_locks(db)
    record(db, context, [], f"{action.replace('_', ' ').capitalize()} Deployment {row.name}")
    return JobOut(deployment_id=str(row.id), action=action, task_id=task_id)


async def replayable(request: Request, context, key: str, body, run, recheck) -> JSONResponse:
    """Run once per (caller, target, key); 202 answers carry the task's Location."""
    print_ = fingerprint(request.method, request.url.path, body)
    store = request.app.state.idempotency
    owner = Slot(context.workspace_id, context.principal.user_id, f"POST {request.url.path}")
    answer = await once(store, owner, key, print_, run, recheck)
    headers = {}
    if answer.status == status.HTTP_202_ACCEPTED:
        task = request.url_for(
            "get_task", ws=request.path_params["ws"], task_id=answer.body["task_id"]
        )
        headers["Location"] = str(task)
    return JSONResponse(answer.body, status_code=answer.status, headers=headers)


def _action_route(segment: str, action: str, operation_id: str, summary: str) -> None:
    permission = PERMISSIONS[action]
    Actor = Annotated[WorkspaceContext, requires_somewhere(permission)]

    async def run_action(
        deployment_id: DeploymentRef,
        context: Actor,
        db: DbSession,
        request: Request,
        key: IdempotencyKey,
    ) -> JobOut:
        def allowed():
            row = use_cases.found(scoped(db, context, permission), deployment_id)
            use_cases.require(context, permission, row.project_id, row.environment_id)
            return row

        async def run() -> Answer:
            job = await _queue(db, context, allowed(), action)
            return Answer(status.HTTP_202_ACCEPTED, job.model_dump())

        return await replayable(request, context, key, None, run, allowed)

    run_action.__name__ = operation_id
    router.post(
        f"/deployments/{{deployment_id}}/{segment}",
        status_code=status.HTTP_202_ACCEPTED,
        operation_id=operation_id,
        summary=summary,
        response_model=JobOut,
    )(run_action)


_action_route("plans", "plan", "plan_deployment", "Queue a plan")
_action_route("applies", "apply", "apply_deployment", "Queue an apply")
_action_route("destroys", "destroy", "destroy_deployment", "Queue a destroy")
_action_route("drifts", "drift", "check_deployment_drift", "Queue a drift check")
_action_route("power-offs", "power_off", "power_off_deployment", "Stop or scale to zero")
_action_route("power-ons", "power_on", "power_on_deployment", "Start or restore capacity")

Approver = Annotated[WorkspaceContext, requires_somewhere("deployments:approve")]


@router.post(
    "/deployments/{deployment_id}/approvals",
    operation_id="approve_deployment",
    summary="Approve the next apply, or revoke the approval",
)
async def approve_deployment(
    deployment_id: DeploymentRef,
    data: ApprovalCreate,
    context: Approver,
    db: DbSession,
    request: Request,
    key: IdempotencyKey,
) -> DeploymentOut:
    async def run() -> Answer:
        repo = scoped(db, context, "deployments:approve")
        approved = use_cases.approve(repo, context, deployment_id, data.approve)
        verb = "Approve" if data.approve else "Revoke approval of"
        record(db, context, [], f"{verb} Deployment {approved.name}")
        return Answer(status.HTTP_200_OK, approved.model_dump())

    def allowed():
        row = use_cases.found(scoped(db, context, "deployments:approve"), deployment_id)
        use_cases.require(context, "deployments:approve", row.project_id, row.environment_id)

    return await replayable(request, context, key, data.model_dump(), run, allowed)
