# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/workflows of /api/v2: definitions, and starting a run."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from src.activity_logs.infrastructure.recorder import record
from src.deploy.infrastructure.output_refs import context_reader, unreadable_refs
from src.deploy.infrastructure.placement import resolve_project
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.stacks.application import stacks
from src.stacks.infrastructure.sql_stacks import SqlStacks
from src.tenancy.application.guards import found
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure import legacy_rows
from src.tenancy.infrastructure.http.context import requires_somewhere
from src.tenancy.infrastructure.v1_scope import bind_workspace
from src.workflows.application import runs_v2, workflows_v2
from src.workflows.application.workflow_dto import RunCreate, RunOut, WorkflowIn, WorkflowOut
from src.workflows.infrastructure.sql_workflows import SqlWorkflowRuns, SqlWorkflows
from src.workflows.infrastructure.workflow_desk import SqlWorkflowDesk

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Workflows"],
    responses=error_responses(401, 403, 404, 409, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires_somewhere("workflows:read")]
Writer = Annotated[WorkspaceContext, requires_somewhere("workflows:write")]
Runner = Annotated[WorkspaceContext, requires_somewhere("workflows:run")]
WorkflowRef = Annotated[str, Path(max_length=20, description="workflow id")]


def workflows(db, context: WorkspaceContext, permission: str) -> SqlWorkflows:
    bind_workspace(db, context.workspace_id)  # the engine reads through v1 repositories
    return SqlWorkflows(db, context.workspace_id, context.visible_projects(permission))


def runs(db, context: WorkspaceContext, permission: str) -> SqlWorkflowRuns:
    bind_workspace(db, context.workspace_id)
    return SqlWorkflowRuns(db, context.workspace_id, context.visible_projects(permission))


def project_of(db, context: WorkspaceContext):
    return lambda squad: legacy_rows.project_of_squad(db.connection(), context.workspace_id, squad)


def _checks(db, context: WorkspaceContext):
    repo = SqlStacks(db, context.workspace_id)

    def stack_visible(name: str) -> bool:
        row = repo.named(name)
        return row is not None and stacks.visible(context, row)

    def reference_errors(variables) -> list[str]:
        return unreadable_refs(db, context.workspace_id, variables, context_reader(context))

    return stack_visible, project_of(db, context), reference_errors


@router.get("/workflows", operation_id="list_workflows", summary="Workflows you can see")
def list_workflows(
    context: Reader, db: DbSession, page: Annotated[PageQuery, Query()]
) -> PageOut[WorkflowOut]:
    return workflows_v2.list_workflows(workflows(db, context, "workflows:read"), page.request())


@router.post(
    "/workflows",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_workflow",
    summary="Define a workflow in a project",
)
def create_workflow(
    data: WorkflowIn, context: Writer, db: DbSession, request: Request, response: Response
) -> WorkflowOut:
    repo = workflows(db, context, "workflows:write")
    place = resolve_project(db, context.workspace_id, data.project)
    created = workflows_v2.create_workflow(repo, context, place, _checks(db, context), data)
    record(db, context, [created.project], f"Create workflow {created.name}")
    location = request.url_for("get_workflow", **request.path_params, workflow_id=created.id)
    response.headers["Location"] = str(location)
    return created


@router.get("/workflows/{workflow_id}", operation_id="get_workflow", summary="One workflow")
def get_workflow(workflow_id: WorkflowRef, context: Reader, db: DbSession) -> WorkflowOut:
    return WorkflowOut.of(found(workflows(db, context, "workflows:read"), workflow_id, "workflow"))


@router.put(
    "/workflows/{workflow_id}",
    operation_id="replace_workflow",
    summary="Replace a workflow's name, project and definition",
)
def replace_workflow(
    workflow_id: WorkflowRef, data: WorkflowIn, context: Writer, db: DbSession
) -> WorkflowOut:
    repo = workflows(db, context, "workflows:write")
    place = resolve_project(db, context.workspace_id, data.project)
    checks = _checks(db, context)
    changed = workflows_v2.replace_workflow(repo, context, place, checks, workflow_id, data)
    record(db, context, [changed.project], f"Update workflow {changed.name}")
    return changed


@router.delete(
    "/workflows/{workflow_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_workflow",
    summary="Delete a workflow; its runs stay",
)
def delete_workflow(workflow_id: WorkflowRef, context: Writer, db: DbSession) -> Response:
    workflows_v2.delete_workflow(workflows(db, context, "workflows:write"), context, workflow_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/workflows/{workflow_id}/runs",
    status_code=status.HTTP_201_CREATED,
    operation_id="run_workflow",
    summary="Start a run: plan, apply or destroy every step, as you",
)
async def run_workflow(
    workflow_id: WorkflowRef,
    data: RunCreate,
    context: Runner,
    db: DbSession,
    request: Request,
    response: Response,
) -> RunOut:
    repo = workflows(db, context, "workflows:run")
    run_repo = runs(db, context, "workflows:run")
    started = await runs_v2.start_run(
        SqlWorkflowDesk(db), repo, run_repo, context, project_of(db, context), workflow_id, data
    )
    location = request.url_for(
        "get_workflow_run", ws=request.path_params["ws"], workflow_run_id=started.id
    )
    response.headers["Location"] = str(location)
    return started
