# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/roles and /permissions of /api/v2."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from src.identity.application import roles as use_cases
from src.identity.application.role_dto import PermissionsOut, RoleCreate, RoleOut, RoleUpdate
from src.identity.infrastructure.sql_roles import SqlRoles
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import AccessChanged, requires

router = APIRouter(
    prefix="/workspaces/{ws}", tags=["Roles"], responses=error_responses(401, 403, 404, 503)
)

RoleRef = Annotated[str, Path(max_length=64, description="role id or key")]
Reader = Annotated[WorkspaceContext, requires("roles:read")]
Writer = Annotated[WorkspaceContext, requires("roles:write")]


@router.get("/permissions", operation_id="list_permissions", summary="Permission catalogue")
def list_permissions(context: Reader) -> PermissionsOut:
    return use_cases.permission_catalogue()


@router.get("/roles", operation_id="list_roles", summary="Built-in and custom roles")
def list_roles(
    context: Reader, db: DbSession, page: Annotated[PageQuery, Query()]
) -> PageOut[RoleOut]:
    return use_cases.list_roles(SqlRoles(db, context.workspace_id), page.request())


@router.post(
    "/roles",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_role",
    summary="Create a custom role from the catalogue",
    responses=error_responses(409, 422),
)
def create_role(
    data: RoleCreate, context: Writer, db: DbSession, request: Request, response: Response
) -> RoleOut:
    created = use_cases.create_role(SqlRoles(db, context.workspace_id), context, data)
    url = request.url_for("get_role", ws=request.path_params["ws"], role=created.id)
    response.headers["Location"] = str(url)
    return created


@router.get("/roles/{role}", operation_id="get_role", summary="One role")
def get_role(role: RoleRef, context: Reader, db: DbSession) -> RoleOut:
    return RoleOut.of(use_cases.found_role(SqlRoles(db, context.workspace_id), role))


@router.patch(
    "/roles/{role}",
    operation_id="update_role",
    summary="Rename, describe or re-scope a custom role",
    responses=error_responses(409, 422),
)
def update_role(
    role: RoleRef, data: RoleUpdate, context: Writer, db: DbSession, changed: AccessChanged
) -> RoleOut:
    roles = SqlRoles(db, context.workspace_id)
    return use_cases.update_role(roles, context, role, data, changed)


@router.delete(
    "/roles/{role}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_role",
    summary="Delete a custom role nobody holds",
    responses=error_responses(409),
)
def delete_role(role: RoleRef, context: Writer, db: DbSession) -> None:
    use_cases.delete_role(SqlRoles(db, context.workspace_id), context, role)
