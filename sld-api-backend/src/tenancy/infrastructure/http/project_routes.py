# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/projects and /workspaces/{ws}/environments of /api/v2."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.application import projects as use_cases
from src.tenancy.application.project_dto import (
    EnvironmentCreate,
    EnvironmentOut,
    EnvironmentUpdate,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
)
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires, requires_somewhere
from src.tenancy.infrastructure.sql_projects import SqlEnvironments, SqlProjects

router = APIRouter(prefix="/workspaces/{ws}", responses=error_responses(401, 403, 404, 503))

ProjectRef = Annotated[str, Path(max_length=64, description="project id or slug")]
EnvironmentRef = Annotated[str, Path(max_length=64, description="environment id")]
Page = Annotated[PageQuery, Query()]
# Reads are filtered per project: a project-scoped binding sees its projects only.
Reader = Annotated[WorkspaceContext, requires_somewhere("projects:read")]
Writer = Annotated[WorkspaceContext, requires("projects:write")]
EnvReader = Annotated[WorkspaceContext, requires_somewhere("environments:read")]
EnvWriter = Annotated[WorkspaceContext, requires("environments:write")]
_P = {"tags": ["Projects"]}
_E = {"tags": ["Environments"]}


def _located(request: Request, response: Response, name: str, **params) -> None:
    response.headers["Location"] = str(request.url_for(name, **request.path_params, **params))


@router.get("/projects", operation_id="list_projects", summary="Projects of a workspace", **_P)
def list_projects(context: Reader, db: DbSession, page: Page) -> PageOut[ProjectOut]:
    visible = context.reached_projects("projects:read")
    return use_cases.list_projects(SqlProjects(db, context.workspace_id), page.request(), visible)


@router.post(
    "/projects",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_project",
    summary="Create a project",
    responses=error_responses(409, 422),
    **_P,
)
def create_project(
    data: ProjectCreate, context: Writer, db: DbSession, request: Request, response: Response
) -> ProjectOut:
    created = use_cases.create_project(SqlProjects(db, context.workspace_id), data)
    _located(request, response, "get_project", project=created.id)
    return created


@router.get("/projects/{project}", operation_id="get_project", summary="One project", **_P)
def get_project(project: ProjectRef, context: Reader, db: DbSession) -> ProjectOut:
    visible = context.reached_projects("projects:read")
    return use_cases.get_project(SqlProjects(db, context.workspace_id), project, visible)


@router.patch(
    "/projects/{project}",
    operation_id="update_project",
    summary="Rename or describe a project",
    responses=error_responses(422),
    **_P,
)
def update_project(
    project: ProjectRef, data: ProjectUpdate, context: Writer, db: DbSession
) -> ProjectOut:
    return use_cases.update_project(SqlProjects(db, context.workspace_id), project, data)


@router.delete(
    "/projects/{project}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_project",
    summary="Delete a project nothing uses",
    responses=error_responses(409),
    **_P,
)
def delete_project(project: ProjectRef, context: Writer, db: DbSession) -> None:
    use_cases.delete_project(SqlProjects(db, context.workspace_id), project)


@router.get(
    "/environments",
    operation_id="list_environments",
    summary="Environments of a workspace, shared and per project",
    **_E,
)
def list_environments(context: EnvReader, db: DbSession, page: Page) -> PageOut[EnvironmentOut]:
    visible = context.reached_projects("environments:read")
    repo = SqlEnvironments(db, context.workspace_id)
    return use_cases.list_environments(repo, page.request(), visible)


@router.post(
    "/environments",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_environment",
    summary="Create an environment, shared or for one project",
    responses=error_responses(409, 422),
    **_E,
)
def create_environment(
    data: EnvironmentCreate, context: EnvWriter, db: DbSession, request: Request, response: Response
) -> EnvironmentOut:
    workspace_id = context.workspace_id
    created = use_cases.create_environment(
        SqlEnvironments(db, workspace_id), SqlProjects(db, workspace_id), data
    )
    _located(request, response, "get_environment", environment=created.id)
    return created


@router.get(
    "/environments/{environment}",
    operation_id="get_environment",
    summary="One environment",
    **_E,
)
def get_environment(
    environment: EnvironmentRef, context: EnvReader, db: DbSession
) -> EnvironmentOut:
    visible = context.reached_projects("environments:read")
    repo = SqlEnvironments(db, context.workspace_id)
    return use_cases.get_environment(repo, environment, visible)


@router.patch(
    "/environments/{environment}",
    operation_id="update_environment",
    summary="Rename, protect or reorder an environment",
    responses=error_responses(422),
    **_E,
)
def update_environment(
    environment: EnvironmentRef, data: EnvironmentUpdate, context: EnvWriter, db: DbSession
) -> EnvironmentOut:
    repo = SqlEnvironments(db, context.workspace_id)
    return use_cases.update_environment(repo, environment, data)


@router.delete(
    "/environments/{environment}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_environment",
    summary="Delete an environment nothing uses",
    responses=error_responses(409),
    **_E,
)
def delete_environment(environment: EnvironmentRef, context: EnvWriter, db: DbSession) -> None:
    use_cases.delete_environment(SqlEnvironments(db, context.workspace_id), environment)
