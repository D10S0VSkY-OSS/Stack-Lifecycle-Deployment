# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/platform/users of /api/v2: user accounts, for the platform admin."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from src.platform_admin.application.user_dto import (
    PasswordSet,
    PlatformUserCreate,
    PlatformUserOut,
    PlatformUserUpdate,
)
from src.platform_admin.infrastructure import v1_users
from src.platform_admin.infrastructure.http.gate import PlatformAdmin
from src.platform_admin.infrastructure.sql_users import users_page
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.infrastructure.http import error_responses

router = APIRouter(
    prefix="/platform/users",
    tags=["Platform"],
    responses=error_responses(401, 403, 503),
)
UserId = Annotated[str, Path(max_length=20, description="user id")]


def page_out(admin: PlatformAdmin, page: PageQuery, pending: bool) -> PageOut[PlatformUserOut]:
    found = users_page(admin.db, page.request(), pending)
    return PageOut(
        items=[PlatformUserOut.of(r) for r in found.items], next_cursor=found.next_cursor
    )


@router.get("", operation_id="list_platform_users", summary="User accounts (not pending)")
def list_users(
    admin: PlatformAdmin, page: Annotated[PageQuery, Query()]
) -> PageOut[PlatformUserOut]:
    return page_out(admin, page, pending=False)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_platform_user",
    summary="Create a user account",
    responses=error_responses(409, 422),
)
async def create_user(
    data: PlatformUserCreate, admin: PlatformAdmin, request: Request, response: Response
) -> PlatformUserOut:
    created = await v1_users.create(admin, data.model_dump())
    response.headers["Location"] = str(request.url_for("get_platform_user", user_id=created.id))
    return PlatformUserOut.of(created)


@router.get(
    "/{user_id}",
    operation_id="get_platform_user",
    name="get_platform_user",
    summary="One user account",
    responses=error_responses(404),
)
def get_user(user_id: UserId, admin: PlatformAdmin) -> PlatformUserOut:
    return PlatformUserOut.of(v1_users.find(admin.db, user_id))


@router.patch(
    "/{user_id}",
    operation_id="update_platform_user",
    summary="Change a user account; only the fields sent change",
    responses=error_responses(404, 409, 422),
)
async def update_user(
    user_id: UserId, data: PlatformUserUpdate, admin: PlatformAdmin
) -> PlatformUserOut:
    target = v1_users.find(admin.db, user_id)
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    return PlatformUserOut.of(await v1_users.update(admin, target, changes))


@router.post(
    "/{user_id}/deactivation",
    operation_id="deactivate_platform_user",
    summary="Deactivate a user account: no sign-in, keys or MCP tokens from now on",
    responses=error_responses(404, 409),
)
async def deactivate_user(user_id: UserId, admin: PlatformAdmin) -> PlatformUserOut:
    target = v1_users.find(admin.db, user_id)
    return PlatformUserOut.of(await v1_users.deactivate(admin, target))


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_platform_user",
    summary="Delete a deactivated user account and its API keys",
    responses=error_responses(404, 409),
)
async def delete_user(user_id: UserId, admin: PlatformAdmin) -> None:
    await v1_users.delete(admin, v1_users.find(admin.db, user_id))


@router.put(
    "/{user_id}/password",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="set_platform_user_password",
    summary="Set a user's password (an admin reset)",
    responses=error_responses(404, 422),
)
async def set_password(user_id: UserId, data: PasswordSet, admin: PlatformAdmin) -> None:
    target = v1_users.find(admin.db, user_id)
    await v1_users.update(admin, target, {"password": data.password})
