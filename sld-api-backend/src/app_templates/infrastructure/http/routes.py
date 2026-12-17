# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/apps of /api/v2: an application in its own new repository.

It acts with the GitHub integration that lends its token to the project, the one that
will clone the repository later; so the caller needs integrations:read across the
workspace besides stacks:write where the stack goes.
"""

from typing import Annotated

from fastapi import APIRouter, status

from src.activity_logs.infrastructure.recorder import record
from src.app_templates.application import create_app as use_case
from src.app_templates.application.create_app import AppCreate, AppOut
from src.app_templates.infrastructure.github import GitHubRepositories
from src.app_templates.infrastructure.template_files import files_of
from src.integrations.infrastructure.git_token import resolve_git_token
from src.shared_kernel.domain.errors import ForbiddenError, ValidationFailedError
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.stacks.application import stacks
from src.stacks.infrastructure import git_hosts
from src.stacks.infrastructure.http.routes import scoped_stacks, wiring
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Stacks"],
    responses=error_responses(401, 403, 404, 409, 422, 503),
)
Writer = Annotated[WorkspaceContext, requires_somewhere("stacks:write")]
GITHUB = "https://github.com"


def _host(db, context: WorkspaceContext, squad: str) -> GitHubRepositories:
    if not context.allows("integrations:read"):
        raise ForbiddenError("missing permission integrations:read", "PERMISSION_DENIED")
    token = resolve_git_token(db, GITHUB, squad)
    if not token:
        raise ValidationFailedError(
            "no GitHub integration lends its token to this project", "GITHUB_NOT_CONNECTED"
        )
    return GitHubRepositories(git_hosts.GitHost("github", git_hosts.origin_of(GITHUB), token))


@router.post(
    "/apps",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_app",
    summary="Create an application's GitHub repository and register its infra/ as a stack",
)
def create_app(data: AppCreate, context: Writer, db: DbSession) -> AppOut:
    repo = scoped_stacks(db, context)
    find_project, save = wiring(db, context)
    squads = stacks.check_new(repo, context, find_project, use_case.stack_of(data))
    host = _host(db, context, squads[0])

    def register(stack):
        return stacks.create_stack(repo, context, find_project, save, stack)

    made = use_case.create_app(host, files_of(data.template), register, data)
    record(db, context, [], f"Create App {made.repository_url}")
    return made
