# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/workflow-runs of /api/v2: follow a run and act on it."""

from typing import Annotated

from fastapi import APIRouter, Path, Query
from pydantic import Field

from src.activity_logs.infrastructure.recorder import record
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.domain.pagination import Page
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.application.guards import found
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere
from src.workflows.application import runs_v2
from src.workflows.application.workflow_dto import RunOut
from src.workflows.infrastructure.http.routes import project_of, runs
from src.workflows.infrastructure.workflow_desk import SqlWorkflowDesk

router = APIRouter(
    prefix="/workspaces/{ws}/workflow-runs",
    tags=["Workflows"],
    responses=error_responses(401, 403, 404, 409, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires_somewhere("workflows:read")]
Runner = Annotated[WorkspaceContext, requires_somewhere("workflows:run")]
Writer = Annotated[WorkspaceContext, requires_somewhere("workflows:write")]
RunRef = Annotated[str, Path(max_length=20, description="workflow run id")]
NodeRef = Annotated[str, Path(max_length=100, description="step key")]


class RunQuery(PageQuery):
    workflow_id: str | None = Field(default=None, description="only this workflow's runs")


@router.get("", operation_id="list_workflow_runs", summary="Runs you can see, newest first")
def list_workflow_runs(
    context: Reader, db: DbSession, query: Annotated[RunQuery, Query()]
) -> PageOut[RunOut]:
    repo, request = runs(db, context, "workflows:read"), query.request()
    page = Page.of(repo.page(request.cursor, request.limit, query.workflow_id), request, str_id)
    items = [runs_v2.view(repo, r) for r in page.items]
    return PageOut[RunOut](items=items, next_cursor=page.next_cursor)


def str_id(row) -> str:
    return str(row.id)


@router.get("/{workflow_run_id}", operation_id="get_workflow_run", summary="A run and its steps")
def get_workflow_run(workflow_run_id: RunRef, context: Reader, db: DbSession) -> RunOut:
    repo = runs(db, context, "workflows:read")
    return runs_v2.view(repo, found(repo, workflow_run_id, "workflow run"))


@router.post(
    "/{workflow_run_id}/advances",
    operation_id="advance_workflow_run",
    summary="Move the run on: collect finished steps, start the ready ones",
)
async def advance_workflow_run(workflow_run_id: RunRef, context: Runner, db: DbSession) -> RunOut:
    return await runs_v2.advance(
        SqlWorkflowDesk(db), runs(db, context, "workflows:run"), context, workflow_run_id
    )


@router.post(
    "/{workflow_run_id}/cancellation",
    operation_id="cancel_workflow_run",
    summary="Cancel a pending or running run",
)
def cancel_workflow_run(workflow_run_id: RunRef, context: Writer, db: DbSession) -> RunOut:
    return runs_v2.cancel(runs(db, context, "workflows:write"), context, workflow_run_id)


@router.post(
    "/{workflow_run_id}/nodes/{node_key}/approvals",
    operation_id="approve_workflow_step",
    summary="Approve a gate",
)
async def approve_workflow_step(
    workflow_run_id: RunRef, node_key: NodeRef, context: Runner, db: DbSession
) -> RunOut:
    repo = runs(db, context, "workflows:run")
    decided = await runs_v2.decide(
        SqlWorkflowDesk(db), repo, context, workflow_run_id, node_key, True
    )
    record(db, context, [decided.project], f"Approve workflow run {decided.id} node {node_key}")
    return decided


@router.post(
    "/{workflow_run_id}/nodes/{node_key}/rejections",
    operation_id="reject_workflow_step",
    summary="Reject a gate; its failure path runs next",
)
async def reject_workflow_step(
    workflow_run_id: RunRef, node_key: NodeRef, context: Runner, db: DbSession
) -> RunOut:
    repo = runs(db, context, "workflows:run")
    decided = await runs_v2.decide(
        SqlWorkflowDesk(db), repo, context, workflow_run_id, node_key, False
    )
    record(db, context, [decided.project], f"Reject workflow run {decided.id} node {node_key}")
    return decided


@router.post(
    "/{workflow_run_id}/nodes/{node_key}/retries",
    operation_id="retry_workflow_step",
    summary="Run a failed or blocked step again, and what follows it",
)
async def retry_workflow_step(
    workflow_run_id: RunRef, node_key: NodeRef, context: Runner, db: DbSession
) -> RunOut:
    repo = runs(db, context, "workflows:run")
    retried = await runs_v2.retry(
        SqlWorkflowDesk(db), repo, context, project_of(db, context), workflow_run_id, node_key
    )
    record(db, context, [retried.project], f"Retry workflow run {retried.id} from node {node_key}")
    return retried
