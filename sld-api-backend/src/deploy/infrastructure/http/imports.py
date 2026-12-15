# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/imports of /api/v2: adopt existing infrastructure as a deployment.

Needs an Idempotency-Key; the key's answer is replayed only after Casbin agrees again
at the body's project and environment.
"""

from typing import Annotated

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from src.deploy.application import deployments as use_cases
from src.deploy.application.dto import ImportCreate, JobOut
from src.deploy.application.import_launch import launch_import
from src.deploy.infrastructure.http.actions import IdempotencyKey, replayable
from src.deploy.infrastructure.http.routes import scoped
from src.deploy.infrastructure.job_desk import SqlJobDesk
from src.deploy.infrastructure.placement import resolve_place
from src.shared_kernel.application.idempotency import Answer
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.stacks.application import stacks
from src.stacks.infrastructure.sql_stacks import SqlStacks
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere
from src.users.infrastructure.models import User

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Deployments"],
    responses=error_responses(401, 403, 404, 409, 422, 503),
)
Importer = Annotated[WorkspaceContext, requires_somewhere("deployments:write")]
NEEDS = ("deployments:write", "deployments:plan")


def _allowed(db, context: WorkspaceContext, data: ImportCreate):
    place = resolve_place(db, context.workspace_id, data.project, data.environment)
    for permission in NEEDS:
        use_cases.require(context, permission, place.project_id, place.environment_id)
    stack = SqlStacks(db, context.workspace_id).named(data.stack)
    use_cases.check_stack_reach(stack, place, lambda s: stacks.visible(context, s))
    return place


@router.post(
    "/imports",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="import_deployment",
    summary="Adopt existing resources: generate config and a plan, apply nothing",
    response_model=JobOut,
)
async def import_deployment(
    data: ImportCreate, context: Importer, db: DbSession, request: Request, key: IdempotencyKey
) -> JSONResponse:
    async def run() -> Answer:
        place = _allowed(db, context, data)
        repo = scoped(db, context, "deployments:write")
        legacy = use_cases.legacy_create(data, place)
        legacy.import_blocks = data.import_blocks
        source = use_cases.source_variables(repo, context, data)
        user = db.get(User, context.principal.user_id)
        queued = await launch_import(SqlJobDesk(db), legacy, place.squad, user, source)
        job = JobOut(
            deployment_id=str(queued["deploy_id"]), action="import", task_id=queued["task"]
        )
        return Answer(status.HTTP_202_ACCEPTED, job.model_dump())

    def recheck() -> None:
        _allowed(db, context, data)

    return await replayable(request, context, key, data.model_dump(), run, recheck)
