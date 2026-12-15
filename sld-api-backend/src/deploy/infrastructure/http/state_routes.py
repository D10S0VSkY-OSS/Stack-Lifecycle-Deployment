# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A deployment's terraform state in /api/v2: outputs, a resource summary and its lock.

The row is found in the caller's reach first (404 otherwise) and the permission is
asked at its project and environment before the remote state is called.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from src.deploy.application import deployments as use_cases
from src.deploy.application.power_plan import PowerPlanOut, power_plan
from src.deploy.application.state_view import (
    LockOut,
    OutputsOut,
    RemoteState,
    ScopeOutputsOut,
    StateOut,
    masked_outputs,
    plain_outputs,
    summary,
)
from src.deploy.infrastructure.http.routes import (
    DeploymentRef,
    Reader,
    Writer,
    project_id_of,
    scoped,
)
from src.shared_kernel.domain.errors import NotFoundError
from src.shared_kernel.domain.pagination import PageRequest
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Deployments"],
    responses=error_responses(401, 403, 404, 422, 503),
)
SCOPE_LIMIT = 200


def remote_state(request: Request) -> RemoteState:
    return request.app.state.remote_state


State = Annotated[RemoteState, Depends(remote_state)]


def _allowed(db, context: WorkspaceContext, deployment_id: str, permission: str):
    row = use_cases.found(scoped(db, context, permission), deployment_id)
    use_cases.require(context, permission, row.project_id, row.environment_id)
    return row


@router.get(
    "/deployments/{deployment_id}/outputs",
    operation_id="get_deployment_outputs",
    summary="Terraform outputs of a deployment, sensitive values masked",
)
def get_deployment_outputs(
    deployment_id: DeploymentRef, context: Reader, db: DbSession, state: State
) -> OutputsOut:
    row = _allowed(db, context, deployment_id, "deployments:read")
    return OutputsOut(outputs=masked_outputs(state.read(row.state_key)))


@router.get(
    "/deployments/{deployment_id}/state",
    operation_id="get_deployment_state",
    summary="Managed resources and outputs of a deployment's state, no attributes",
)
def get_deployment_state(
    deployment_id: DeploymentRef, context: Reader, db: DbSession, state: State
) -> StateOut:
    row = _allowed(db, context, deployment_id, "deployments:read")
    return summary(state.read(row.state_key))


@router.get(
    "/deployments/{deployment_id}/power-plan",
    operation_id="get_deployment_power_plan",
    summary="Dry run: the resources power off and on would touch, from the stored state",
)
def get_deployment_power_plan(
    deployment_id: DeploymentRef, context: Reader, db: DbSession, state: State
) -> PowerPlanOut:
    row = _allowed(db, context, deployment_id, "deployments:read")
    return power_plan(row, state.read(row.state_key))


@router.put(
    "/deployments/{deployment_id}/lock",
    operation_id="lock_deployment_state",
    summary="Lock the deployment's terraform state",
)
def lock_deployment_state(
    deployment_id: DeploymentRef, context: Writer, db: DbSession, state: State
) -> LockOut:
    row = _allowed(db, context, deployment_id, "deployments:write")
    state.lock(row.state_key)
    return LockOut(deployment_id=str(row.id), locked=True)


@router.delete(
    "/deployments/{deployment_id}/lock",
    operation_id="unlock_deployment_state",
    summary="Release the deployment's terraform state lock",
)
def unlock_deployment_state(
    deployment_id: DeploymentRef, context: Writer, db: DbSession, state: State
) -> LockOut:
    row = _allowed(db, context, deployment_id, "deployments:write")
    state.unlock(row.state_key)
    return LockOut(deployment_id=str(row.id), locked=False)


@router.get(
    "/deployment-outputs",
    operation_id="list_scope_outputs",
    summary="Non-sensitive outputs of the deployments of a project (and environment)",
)
def list_scope_outputs(
    context: Reader,
    db: DbSession,
    state: State,
    project: Annotated[str, Query(max_length=64, description="project id or slug")],
    environment: Annotated[str | None, Query(max_length=64, description="environment id")] = None,
) -> list[ScopeOutputsOut]:
    repo = scoped(db, context, "deployments:read")
    project_id = project_id_of(db, context, project)
    if environment is not None:  # asked for one place: refuse it outright when not readable
        use_cases.require(context, "deployments:read", project_id, _uuid(environment))
    rows = repo.page(PageRequest(limit=SCOPE_LIMIT), project_id)
    in_scope = [r for r in rows if _readable(context, r, environment)]
    return [out for out in (_scope_row(state, r) for r in in_scope) if out.outputs]


def _uuid(value: str):
    try:
        return uuid.UUID(value)
    except ValueError as error:
        raise NotFoundError("no such environment") from error


def _readable(context: WorkspaceContext, row, environment: str | None) -> bool:
    """A binding may reach one environment only: every row is asked where it runs."""
    wanted = environment is None or str(row.environment_id) == environment
    return wanted and context.allows("deployments:read", row.project_id, row.environment_id)


def _scope_row(state: RemoteState, row) -> ScopeOutputsOut:
    try:
        outputs = plain_outputs(state.read(row.state_key))
    except Exception:  # best effort per deployment, as v1: a missing state is skipped
        outputs = {}
    return ScopeOutputsOut(
        deployment_id=str(row.id), name=row.name, stack=row.stack_name, outputs=outputs
    )
