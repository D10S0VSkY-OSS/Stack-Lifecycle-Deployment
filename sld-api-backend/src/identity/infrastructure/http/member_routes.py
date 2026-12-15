# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/members and their role bindings, of /api/v2."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from src.identity.application import members as use_cases
from src.identity.application.role_dto import BindingCreate, MemberOut, MemberUpdate
from src.identity.infrastructure.sql_members import SqlMembers
from src.identity.infrastructure.sql_roles import SqlRoles
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import AccessChanged, requires
from src.tenancy.infrastructure.sql_projects import SqlEnvironments, SqlProjects

router = APIRouter(
    prefix="/workspaces/{ws}/members",
    tags=["Members"],
    responses=error_responses(401, 403, 404, 503),
)

MemberRef = Annotated[str, Path(max_length=20, description="member id")]
BindingRef = Annotated[str, Path(max_length=20, description="binding id")]
Reader = Annotated[WorkspaceContext, requires("members:read")]
Writer = Annotated[WorkspaceContext, requires("members:write")]


def _members(db, context: WorkspaceContext) -> SqlMembers:
    return SqlMembers(db, context.workspace_id)


@router.get("", operation_id="list_members", summary="Members and their bindings")
def list_members(
    context: Reader, db: DbSession, page: Annotated[PageQuery, Query()]
) -> PageOut[MemberOut]:
    return use_cases.list_members(_members(db, context), page.request())


@router.get("/{member}", operation_id="get_member", summary="One member")
def get_member(member: MemberRef, context: Reader, db: DbSession) -> MemberOut:
    return use_cases.get_member(_members(db, context), member)


@router.patch(
    "/{member}",
    operation_id="update_member",
    summary="Make or unmake an owner (owners only)",
    responses=error_responses(409, 422),
)
def update_member(
    member: MemberRef, data: MemberUpdate, context: Writer, db: DbSession, changed: AccessChanged
) -> MemberOut:
    return use_cases.set_owner(_members(db, context), context, member, data, changed)


@router.delete(
    "/{member}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_member",
    summary="Remove a member; the last owner stays",
    responses=error_responses(409),
)
def delete_member(member: MemberRef, context: Writer, db: DbSession, changed: AccessChanged):
    roles = SqlRoles(db, context.workspace_id)
    use_cases.remove_member(_members(db, context), roles, context, member, changed)


@router.post(
    "/{member}/bindings",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_binding",
    summary="Grant a role, workspace-wide or on one project / environment",
    responses=error_responses(409, 422),
)
def create_binding(
    member: MemberRef,
    data: BindingCreate,
    context: Writer,
    db: DbSession,
    changed: AccessChanged,
    request: Request,
    response: Response,
) -> MemberOut:
    ws = context.workspace_id
    places = (SqlProjects(db, ws), SqlEnvironments(db, ws))
    members, roles = _members(db, context), SqlRoles(db, ws)
    bound = use_cases.bind(members, roles, places, context, member, data, changed)
    url = request.url_for("get_member", ws=request.path_params["ws"], member=member)
    response.headers["Location"] = str(url)
    return bound


@router.delete(
    "/{member}/bindings/{binding}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_binding",
    summary="Take a role binding back",
)
def delete_binding(
    member: MemberRef, binding: BindingRef, context: Writer, db: DbSession, changed: AccessChanged
) -> None:
    roles = SqlRoles(db, context.workspace_id)
    use_cases.unbind(_members(db, context), roles, context, member, binding, changed)
