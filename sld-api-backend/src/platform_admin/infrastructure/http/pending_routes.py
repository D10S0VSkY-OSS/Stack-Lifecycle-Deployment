# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/platform/pending-users of /api/v2: self-registered accounts waiting for an admin."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from src.platform_admin.application.user_dto import Approval, PlatformUserOut
from src.platform_admin.infrastructure import v1_users
from src.platform_admin.infrastructure.http.gate import PlatformAdmin
from src.platform_admin.infrastructure.http.user_routes import UserId, page_out
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.infrastructure.http import error_responses

router = APIRouter(
    prefix="/platform/pending-users",
    tags=["Platform"],
    responses=error_responses(401, 403, 503),
)


@router.get("", operation_id="list_pending_users", summary="Accounts waiting for approval")
def list_pending(
    admin: PlatformAdmin, page: Annotated[PageQuery, Query()]
) -> PageOut[PlatformUserOut]:
    return page_out(admin, page, pending=True)


@router.post(
    "/{user_id}/approval",
    operation_id="approve_pending_user",
    summary="Approve a pending account with a role and its squads",
    responses=error_responses(404, 409, 422),
)
async def approve(user_id: UserId, data: Approval, admin: PlatformAdmin) -> PlatformUserOut:
    target = v1_users.find_pending(admin.db, user_id)
    return PlatformUserOut.of(await v1_users.approve(admin, target, data.role, data.squad))


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="reject_pending_user",
    summary="Reject a pending account: it is deleted",
    responses=error_responses(404),
)
async def reject(user_id: UserId, admin: PlatformAdmin) -> None:
    await v1_users.reject(admin, v1_users.find_pending(admin.db, user_id))
