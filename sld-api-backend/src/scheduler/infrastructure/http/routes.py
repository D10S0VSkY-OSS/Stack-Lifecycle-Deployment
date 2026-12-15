# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/schedules of /api/v2: recurring actions and their runs."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from src.scheduler.application import schedules as use_cases
from src.scheduler.application.dto import (
    ScheduleCreate,
    ScheduleOut,
    ScheduleQuery,
    ScheduleRunOut,
    ScheduleUpdate,
)
from src.scheduler.infrastructure.http.manual_run import run_schedule_now
from src.scheduler.infrastructure.sql_schedules import SqlSchedules, find_target
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere
from src.tenancy.infrastructure.v1_scope import bind_workspace

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Schedules"],
    responses=error_responses(401, 403, 404, 422, 503),
)
# Per item: a project-scoped binding reaches the schedules of its projects only.
Reader = Annotated[WorkspaceContext, requires_somewhere("schedules:read")]
Writer = Annotated[WorkspaceContext, requires_somewhere("schedules:write")]
ScheduleRef = Annotated[str, Path(max_length=64, description="schedule id")]
Page = Annotated[PageQuery, Query()]


def _repo(db, context: WorkspaceContext, permission: str) -> SqlSchedules:
    bind_workspace(db, context.workspace_id)  # target lookups reuse the v1 repositories
    return SqlSchedules(db, context.workspace_id, context.visible_projects(permission))


def _targets(db):
    return lambda field, target_id: find_target(db, field, target_id)


@router.get("/schedules", operation_id="list_schedules", summary="Schedules of a workspace")
def list_schedules(
    context: Reader,
    db: DbSession,
    query: Annotated[ScheduleQuery, Query()],
) -> PageOut[ScheduleOut]:
    repo = _repo(db, context, "schedules:read")
    return use_cases.list_schedules(repo, query.request(), query.deployment_id)


@router.post(
    "/schedules",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_schedule",
    summary="Schedule an action; you must be allowed to run it yourself",
)
def create_schedule(
    data: ScheduleCreate, context: Writer, db: DbSession, request: Request, response: Response
) -> ScheduleOut:
    repo = _repo(db, context, "schedules:write")
    created = use_cases.create_schedule(repo, context, _targets(db), data)
    location = request.url_for("get_schedule", **request.path_params, schedule_id=created.id)
    response.headers["Location"] = str(location)
    return created


@router.get("/schedules/{schedule_id}", operation_id="get_schedule", summary="One schedule")
def get_schedule(schedule_id: ScheduleRef, context: Reader, db: DbSession) -> ScheduleOut:
    return ScheduleOut.of(use_cases.found(_repo(db, context, "schedules:read"), schedule_id))


@router.patch(
    "/schedules/{schedule_id}",
    operation_id="update_schedule",
    summary="Change when it runs, or pause it; a change makes you its owner",
)
def update_schedule(
    schedule_id: ScheduleRef, data: ScheduleUpdate, context: Writer, db: DbSession
) -> ScheduleOut:
    repo = _repo(db, context, "schedules:write")
    return use_cases.update_schedule(repo, context, _targets(db), schedule_id, data)


@router.delete(
    "/schedules/{schedule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_schedule",
    summary="Delete a schedule and its runs",
)
def delete_schedule(schedule_id: ScheduleRef, context: Writer, db: DbSession) -> Response:
    use_cases.delete_schedule(_repo(db, context, "schedules:write"), schedule_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/schedules/{schedule_id}/runs",
    operation_id="list_schedule_runs",
    summary="Runs of a schedule, newest first",
)
def list_schedule_runs(
    schedule_id: ScheduleRef, context: Reader, db: DbSession, page: Page
) -> PageOut[ScheduleRunOut]:
    repo = _repo(db, context, "schedules:read")
    return use_cases.list_runs(repo, schedule_id, page.request())


@router.post(
    "/schedules/{schedule_id}/runs",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="run_schedule",
    summary="Run it now, as you; the dispatcher's gates apply",
    responses=error_responses(409),
)
async def run_schedule(schedule_id: ScheduleRef, context: Writer, db: DbSession) -> ScheduleRunOut:
    repo = _repo(db, context, "schedules:write")
    return await run_schedule_now(db, repo, context, schedule_id)
