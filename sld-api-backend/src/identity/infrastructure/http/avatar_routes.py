# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Profile photos of /api/v2: the caller's own, and a co-member's by username (the
deployment and run lists only carry usernames). Someone outside the workspace, or
without a photo, answers 404 alike."""

from typing import Annotated

from fastapi import APIRouter, Path, Response

from src.identity.domain.sso import ProfilePhoto
from src.identity.infrastructure.http.dependencies import CurrentPrincipal
from src.identity.infrastructure.sql_user_avatars import SqlUserAvatars
from src.shared_kernel.domain.errors import NotFoundError
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere

router = APIRouter(tags=["Me"], responses=error_responses(401, 404, 503))

# Every role reads members somewhere, so any co-member sees the photos.
Reader = Annotated[WorkspaceContext, requires_somewhere("members:read")]
Username = Annotated[str, Path(max_length=50, description="the member's username")]
HEADERS = {
    "Cache-Control": "private, max-age=3600",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "sandbox; default-src 'none'",
}
_IMAGE = {200: {"content": {m: {} for m in ("image/png", "image/jpeg", "image/webp")}}}


def _image(photo: ProfilePhoto | None) -> Response:
    if photo is None:
        raise NotFoundError("no profile photo")
    return Response(content=photo.data, media_type=photo.mime, headers=HEADERS)


@router.get(
    "/me/avatar",
    operation_id="get_my_avatar",
    summary="The caller's profile photo, from their last SSO sign-in",
    response_class=Response,
    responses=_IMAGE,
)
def get_my_avatar(principal: CurrentPrincipal, db: DbSession) -> Response:
    return _image(SqlUserAvatars(db).of_user(principal.user_id))


@router.get(
    "/workspaces/{ws}/avatars/{username}",
    tags=["Members"],
    operation_id="get_member_avatar",
    summary="A member's profile photo, by username",
    response_class=Response,
    responses={**_IMAGE, **error_responses(403)},
)
def get_member_avatar(username: Username, context: Reader, db: DbSession) -> Response:
    return _image(SqlUserAvatars(db).of_member(context.workspace_id, username))
