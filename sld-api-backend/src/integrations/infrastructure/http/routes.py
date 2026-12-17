# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/integrations of /api/v2: workspace credentials, never echoed."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status
from fastapi.concurrency import run_in_threadpool

from src.activity_logs.infrastructure.recorder import record
from src.deploy.infrastructure.placement import resolve_project
from src.integrations.application import integrations as use_cases
from src.integrations.application.dto import (
    IntegrationCheckOut,
    IntegrationCreate,
    IntegrationOut,
    IntegrationUpdate,
)
from src.integrations.infrastructure.connection_test import test_connection
from src.integrations.infrastructure.safe_http import UnsafeEndpoint, check_base_url
from src.integrations.infrastructure.sql_integrations import SqlIntegrations, opened, seal
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.domain.errors import ValidationFailedError
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.application.guards import found
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires
from src.tenancy.infrastructure.legacy_rows import project_of_squad

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Integrations"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires("integrations:read")]
Writer = Annotated[WorkspaceContext, requires("integrations:write")]
IntegrationRef = Annotated[str, Path(max_length=20, description="integration id")]


def _repo(db, context: WorkspaceContext) -> SqlIntegrations:
    return SqlIntegrations(db, context.workspace_id)


def _vetted(base_url: str | None) -> None:
    try:
        check_base_url(base_url)
    except UnsafeEndpoint:
        raise ValidationFailedError(
            "base_url must be https on a public address", "UNSAFE_BASE_URL"
        ) from None


def _squad_of(db, context: WorkspaceContext):
    """Takes a project ref, or the squad name this API answers, so an edit can send it back."""

    def squad_of(ref: str) -> str:
        if project_of_squad(db.connection(), context.workspace_id, ref):
            return ref
        return resolve_project(db, context.workspace_id, ref)[1]

    return squad_of


@router.get("/integrations", operation_id="list_integrations", summary="Integrations")
def list_integrations(
    context: Reader, db: DbSession, page: Annotated[PageQuery, Query()]
) -> PageOut[IntegrationOut]:
    return use_cases.list_integrations(_repo(db, context), page.request())


@router.post(
    "/integrations",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_integration",
    summary="Store an integration; its token is sealed",
    responses=error_responses(409),
)
def create_integration(
    data: IntegrationCreate, context: Writer, db: DbSession, request: Request, response: Response
) -> IntegrationOut:
    _vetted(data.base_url)
    repo = _repo(db, context)
    created = use_cases.create_integration(repo, _squad_of(db, context), seal, data)
    record(db, context, created.projects, f"Create integration {data.provider}:{data.name}")
    location = request.url_for("get_integration", **request.path_params, integration_id=created.id)
    response.headers["Location"] = str(location)
    return created


@router.get(
    "/integrations/{integration_id}", operation_id="get_integration", summary="One integration"
)
def get_integration(integration_id: IntegrationRef, context: Reader, db: DbSession):
    return IntegrationOut.of(found(_repo(db, context), integration_id, "integration"))


@router.patch(
    "/integrations/{integration_id}",
    operation_id="update_integration",
    summary="Change an integration; an omitted token keeps the stored one",
    responses=error_responses(409),
)
def update_integration(
    integration_id: IntegrationRef, data: IntegrationUpdate, context: Writer, db: DbSession
) -> IntegrationOut:
    _vetted(data.base_url)
    squad_of = _squad_of(db, context)
    changed = use_cases.update_integration(_repo(db, context), squad_of, seal, integration_id, data)
    record(db, context, changed.projects, f"Update integration {changed.name}")
    return changed


@router.delete(
    "/integrations/{integration_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_integration",
    summary="Delete an integration",
)
def delete_integration(integration_id: IntegrationRef, context: Writer, db: DbSession):
    repo = _repo(db, context)
    repo.delete(found(repo, integration_id, "integration"))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/integrations/{integration_id}/checks",
    operation_id="check_integration",
    summary="Try the stored credentials against the provider",
)
async def check_integration(
    integration_id: IntegrationRef, context: Writer, db: DbSession
) -> IntegrationCheckOut:
    row = found(_repo(db, context), integration_id, "integration")
    answer = await run_in_threadpool(test_connection, row.provider, **opened(row))
    return IntegrationCheckOut(**answer)
