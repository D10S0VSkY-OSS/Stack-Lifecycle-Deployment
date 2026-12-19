# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/deployments of /api/v2: the records; runs are in actions.py."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status
from sqlalchemy.orm import Session

from src.activity_logs.infrastructure.recorder import record
from src.deploy.application import deployments as use_cases
from src.deploy.application.dto import (
    DeploymentCreate,
    DeploymentOut,
    DeploymentQuery,
    DeploymentUpdate,
    VariablesOut,
)
from src.deploy.application.launch import launch_deployment
from src.deploy.infrastructure.apply_gate import SqlApplyGate
from src.deploy.infrastructure.job_desk import SqlJobDesk
from src.deploy.infrastructure.output_refs import context_reader
from src.deploy.infrastructure.placement import resolve_place
from src.deploy.infrastructure.sql_deployments import SqlDeployments
from src.scheduler.infrastructure import repositories as schedules
from src.shared.helpers.get_data import check_not_protected
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.errors import NotFoundError
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.stack_forms.infrastructure.http.deploy_guard import checked_variables, masked_variables
from src.stacks.application import stacks
from src.stacks.infrastructure.sql_stacks import SqlStacks
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere
from src.tenancy.infrastructure.sql_projects import SqlProjects
from src.tenancy.infrastructure.v1_scope import bind_workspace
from src.users.infrastructure.models import User

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Deployments"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires_somewhere("deployments:read")]
Writer = Annotated[WorkspaceContext, requires_somewhere("deployments:write")]
Destroyer = Annotated[WorkspaceContext, requires_somewhere("deployments:destroy")]
DeploymentRef = Annotated[str, Path(max_length=20, description="deployment id")]


def scoped(db: Session, context: WorkspaceContext, permission: str) -> SqlDeployments:
    bind_workspace(db, context.workspace_id)  # v1 helpers (stacks, locks) read through it
    return SqlDeployments(db, context.workspace_id, context.visible_places(permission))


@router.get("/deployments", operation_id="list_deployments", summary="Deployments you can see")
def list_deployments(
    context: Reader, db: DbSession, query: Annotated[DeploymentQuery, Query()]
) -> PageOut[DeploymentOut]:
    repo = scoped(db, context, "deployments:read")
    project_id = project_id_of(db, context, query.project) if query.project else None
    filters = {
        "project_id": project_id,
        "stack": query.stack,
        "workflow_run": query.workflow_run,
        "cloud": query.cloud,
        "engine": query.engine,
    }
    return use_cases.list_deployments(repo, query.request(), **filters)


def project_id_of(db: Session, context: WorkspaceContext, ref: str):
    project = SqlProjects(db, context.workspace_id).find(ref)
    if project is None:
        raise NotFoundError("no such project")
    return project.id


@router.post(
    "/deployments",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_deployment",
    summary="Create a deployment and queue its first apply (a plan on a gated stack)",
    responses=error_responses(409),
)
async def create_deployment(
    data: DeploymentCreate, context: Writer, db: DbSession, request: Request, response: Response
) -> DeploymentOut:
    repo = scoped(db, context, "deployments:write")
    place = resolve_place(db, context.workspace_id, data.project, data.environment)
    run = "deployments:plan" if data.plan_only else "deployments:apply"
    for permission in ("deployments:write", run):
        use_cases.require(context, permission, place.project_id, place.environment_id)
    stack = SqlStacks(db, context.workspace_id).named(data.stack)
    use_cases.check_stack_reach(stack, place, lambda s: stacks.visible(context, s))
    approver = context.allows("deployments:approve", place.project_id, place.environment_id)
    user = db.get(User, context.principal.user_id)
    source = use_cases.source_variables(repo, context, data)
    legacy = use_cases.legacy_create(data, place)
    row, _ = await launch_deployment(
        SqlJobDesk(db), SqlApplyGate(db), legacy, user, approver, source, data.plan_only
    )
    created = use_cases.out(repo, row)
    record(db, context, [], f"Create Deployment {created.name} ({created.action})")
    location = request.url_for("get_deployment", **request.path_params, deployment_id=created.id)
    response.headers["Location"] = str(location)
    return created


@router.get("/deployments/{deployment_id}", operation_id="get_deployment", summary="One deployment")
def get_deployment(deployment_id: DeploymentRef, context: Reader, db: DbSession) -> DeploymentOut:
    repo = scoped(db, context, "deployments:read")
    return use_cases.out(repo, use_cases.found(repo, deployment_id))


@router.patch(
    "/deployments/{deployment_id}",
    operation_id="update_deployment",
    summary="Change what the next run uses; nothing runs",
    responses=error_responses(409),
)
def update_deployment(
    deployment_id: DeploymentRef, data: DeploymentUpdate, context: Writer, db: DbSession
) -> DeploymentOut:
    repo = scoped(db, context, "deployments:write")

    def check(row, variables):
        stack = _stack(db, row.stack_name)
        return checked_variables(
            db, stack, variables, row.tfvar_file, row.variables, reader=context_reader(context)
        )

    return use_cases.update_deployment(
        repo, context, deployment_id, data, check, check_not_protected
    )


@router.delete(
    "/deployments/{deployment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_deployment",
    summary="Forget a deployment and its schedules; destroy it first",
    responses=error_responses(409),
)
def delete_deployment(deployment_id: DeploymentRef, context: Destroyer, db: DbSession) -> Response:
    repo = scoped(db, context, "deployments:destroy")

    def forget(deploy_id):
        schedules.delete_by_deploy_id(db, deploy_id)

    name = use_cases.delete_deployment(repo, context, deployment_id, check_not_protected, forget)
    record(db, context, [], f"Delete Deployment {name}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/deployments/{deployment_id}/variables",
    operation_id="get_deployment_variables",
    summary="Variables of a deployment, sensitive values masked",
)
def get_deployment_variables(
    deployment_id: DeploymentRef, context: Reader, db: DbSession
) -> VariablesOut:
    repo = scoped(db, context, "deployments:read")
    return use_cases.variables_of(repo, lambda s, v: masked_variables(db, s, v), deployment_id)


def _stack(db: Session, stack_name: str):
    from src.shared.helpers.get_data import stack

    return stack(db, stack_name=stack_name)
