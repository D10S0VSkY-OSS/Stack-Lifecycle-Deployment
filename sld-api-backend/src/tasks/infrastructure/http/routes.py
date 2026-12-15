# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/tasks of /api/v2: queued runs, their state and their live log.

A task is visible where its deployment's project is (deployments:read); another
project's or tenant's task is a 404, also for the log, whose channel is the bare id.
"""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from src.deploy.infrastructure.sql_deployments import SqlDeployments
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.errors import NotFoundError
from src.shared_kernel.domain.pagination import Page
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tasks.application.dto import TaskOut, TaskQuery, TaskStateOut
from src.tasks.application.observe import observe_task
from src.tasks.infrastructure.log_stream import tail
from src.tasks.infrastructure.repositories import delete_celery_task_meta_by_task_id
from src.tasks.infrastructure.sql_tasks import SqlTasks, cursor_of
from src.tasks.infrastructure.task_desk import CeleryTaskDesk
from src.tenancy.application.guards import require
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere
from src.tenancy.infrastructure.v1_scope import bind_workspace

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Tasks"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires_somewhere("deployments:read")]
Writer = Annotated[WorkspaceContext, requires_somewhere("deployments:write")]
TaskRef = Annotated[str, Path(max_length=64, description="task id")]
EVENT_STREAM = {200: {"content": {"text/event-stream": {}}, "description": "SSE lines"}}


def _found(db: Session, context: WorkspaceContext, task_id: str, permission="deployments:read"):
    bind_workspace(db, context.workspace_id)  # observing a task updates its deployment
    repo = SqlTasks(db, context.workspace_id, context.visible_places(permission))
    row = repo.find(task_id)
    if row is None:
        raise NotFoundError("no such task")
    return row


@router.get("/tasks", operation_id="list_tasks", summary="Tasks you can see, newest first")
def list_tasks(
    context: Reader, db: DbSession, query: Annotated[TaskQuery, Query()]
) -> PageOut[TaskOut]:
    repo = SqlTasks(db, context.workspace_id, context.visible_places("deployments:read"))
    request = query.request()
    page = Page.of(repo.page(request, query.deployment_id), request, key_of=cursor_of)
    return PageOut[TaskOut](items=[TaskOut.of(r) for r in page.items], next_cursor=page.next_cursor)


@router.get("/tasks/{task_id}", operation_id="get_task", summary="A task and its state")
def get_task(task_id: TaskRef, context: Reader, db: DbSession) -> TaskStateOut:
    row = _found(db, context, task_id)
    result = observe_task(CeleryTaskDesk(db), task_id)["result"]
    return TaskStateOut(
        **TaskOut.of(row).model_dump(), state=result["state"], output=result["module"]
    )


@router.get(
    "/tasks/{task_id}/logs",
    operation_id="stream_task_logs",
    summary="Live output of a task (Server-Sent Events)",
    response_class=StreamingResponse,
    responses=EVENT_STREAM,
)
def stream_task_logs(task_id: TaskRef, context: Reader, db: DbSession) -> StreamingResponse:
    _found(db, context, task_id)
    db.close()  # the stream can last hours; it needs no connection
    return StreamingResponse(
        tail(task_id),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"},
    )


@router.delete(
    "/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="drop_task_result",
    summary="Drop a stuck task's stored result so its deployment can run again",
)
def drop_task_result(task_id: TaskRef, context: Writer, db: DbSession) -> Response:
    row = _found(db, context, task_id, "deployments:write")
    require(context, "deployments:write", row.project_id, _environment_of(db, context, row))
    delete_celery_task_meta_by_task_id(db, row.task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _environment_of(db: Session, context: WorkspaceContext, task):
    """Where the task's deployment runs; none once the deployment is gone."""
    deployment = SqlDeployments(db, context.workspace_id).find(str(task.deploy_id))
    return None if deployment is None else deployment.environment_id
