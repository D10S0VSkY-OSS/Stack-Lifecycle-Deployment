# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/platform/roles of /api/v2: the v1 role catalogue, for the platform admin."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from src.platform_admin.application.role_dto import (
    CapabilitiesOut,
    PlatformRoleCreate,
    PlatformRoleOut,
    PlatformRoleUpdate,
)
from src.platform_admin.infrastructure import v1_roles
from src.platform_admin.infrastructure.http.gate import PlatformAdmin
from src.roles.domain.entities.roles import CAPABILITIES
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.domain.pagination import Page
from src.shared_kernel.infrastructure.http import error_responses

router = APIRouter(prefix="/platform", tags=["Platform"], responses=error_responses(401, 403, 503))
RoleId = Annotated[str, Path(max_length=20, description="role id")]


@router.get("/roles", operation_id="list_platform_roles", summary="The role catalogue")
def list_roles(
    admin: PlatformAdmin, page: Annotated[PageQuery, Query()]
) -> PageOut[PlatformRoleOut]:
    request = page.request()
    after = int(request.cursor) if (request.cursor or "").isdigit() else -1
    rows = [r for r in v1_roles.every_role(admin.db) if r.id > after]
    rows.sort(key=lambda r: r.id)
    found = Page.of(rows[: request.limit + 1], request, lambda r: str(r.id))
    return PageOut(
        items=[PlatformRoleOut.of(r) for r in found.items], next_cursor=found.next_cursor
    )


@router.get(
    "/role-capabilities",
    operation_id="list_platform_role_capabilities",
    summary="What a role can grant",
)
def list_capabilities(admin: PlatformAdmin) -> CapabilitiesOut:
    return CapabilitiesOut(capabilities=list(CAPABILITIES))


@router.get(
    "/roles/{role_id}",
    operation_id="get_platform_role",
    name="get_platform_role",
    summary="One role",
    responses=error_responses(404),
)
def get_role(role_id: RoleId, admin: PlatformAdmin) -> PlatformRoleOut:
    return PlatformRoleOut.of(v1_roles.find(admin.db, role_id))


@router.post(
    "/roles",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_platform_role",
    summary="Create a custom role (owner only)",
    responses=error_responses(409, 422),
)
async def create_role(
    data: PlatformRoleCreate, admin: PlatformAdmin, request: Request, response: Response
) -> PlatformRoleOut:
    row = await v1_roles.create(admin, data.model_dump())
    response.headers["Location"] = str(request.url_for("get_platform_role", role_id=row.id))
    return PlatformRoleOut.of(row)


@router.patch(
    "/roles/{role_id}",
    operation_id="update_platform_role",
    summary="Change a custom role (owner only); system roles are read-only",
    responses=error_responses(404, 409, 422),
)
async def update_role(
    role_id: RoleId, data: PlatformRoleUpdate, admin: PlatformAdmin
) -> PlatformRoleOut:
    changes = data.model_dump(exclude_unset=True)
    return PlatformRoleOut.of(await v1_roles.update(admin, role_id, changes))


@router.delete(
    "/roles/{role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_platform_role",
    summary="Delete a custom role (owner only)",
    responses=error_responses(404, 409),
)
async def delete_role(role_id: RoleId, admin: PlatformAdmin) -> None:
    await v1_roles.delete(admin, role_id)
