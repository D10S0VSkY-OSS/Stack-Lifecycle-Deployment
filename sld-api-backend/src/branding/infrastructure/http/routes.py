# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/branding and its logo, of /api/v2."""

from typing import Annotated

from fastapi import APIRouter, File, Header, Query, Request, Response, UploadFile

from src.branding.application import branding as use_cases
from src.branding.application.dto import BrandingIn, BrandingOut
from src.branding.domain.logo import MAX_BYTES
from src.branding.infrastructure.logo_images import reencode
from src.branding.infrastructure.sql_branding import SqlBranding
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import CurrentWorkspace, requires

router = APIRouter(
    prefix="/workspaces/{ws}/branding",
    tags=["Branding"],
    responses=error_responses(401, 404, 503),
)

Editor = Annotated[WorkspaceContext, requires(use_cases.EDIT)]
LOGO_ROUTE = "get_branding_logo"
LOGO_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "sandbox; default-src 'none'",
}
_LOGO_CONTENT = {"content": {m: {} for m in ("image/png", "image/jpeg", "image/webp")}}


def _logo_url(request: Request, context: WorkspaceContext) -> use_cases.LogoUrl:
    path = request.url_for(LOGO_ROUTE, ws=str(context.workspace_id)).path
    return lambda sha: f"{path}?v={sha}"


def _repo(db, context: WorkspaceContext) -> SqlBranding:
    return SqlBranding(db, context.workspace_id)


@router.get("", operation_id="get_branding", summary="The workspace's branding")
def get_branding(context: CurrentWorkspace, db: DbSession, request: Request) -> BrandingOut:
    return use_cases.get_branding(_repo(db, context), context, _logo_url(request, context))


@router.put(
    "",
    operation_id="update_branding",
    summary="Replace preset, name, colours, font and sidebar gradient",
    responses=error_responses(403, 409, 422),
)
def update_branding(
    data: BrandingIn, context: Editor, db: DbSession, request: Request
) -> BrandingOut:
    url = _logo_url(request, context)
    return use_cases.update_branding(_repo(db, context), context, data, url)


@router.put(
    "/logo",
    operation_id="upload_branding_logo",
    summary="Upload the logo: PNG, JPEG or WebP, at most 2 MB, redrawn server-side",
    responses=error_responses(403, 409, 422),
)
def upload_branding_logo(
    logo: Annotated[UploadFile, File()], context: Editor, db: DbSession, request: Request
) -> BrandingOut:
    data = logo.file.read(MAX_BYTES + 1)  # one byte more is enough to refuse it
    url = _logo_url(request, context)
    return use_cases.upload_logo(_repo(db, context), context, reencode, data, url)


@router.delete(
    "/logo",
    operation_id="delete_branding_logo",
    summary="Remove the logo",
    responses=error_responses(403, 409),
)
def delete_branding_logo(context: Editor, db: DbSession, request: Request) -> BrandingOut:
    url = _logo_url(request, context)
    return use_cases.delete_logo(_repo(db, context), context, url)


@router.get(
    "/logo",
    name=LOGO_ROUTE,
    operation_id=LOGO_ROUTE,
    summary="The logo's bytes, typed by their content",
    response_class=Response,
    responses={200: _LOGO_CONTENT, 304: {"description": "unchanged since that ETag"}},
)
def get_branding_logo(
    context: CurrentWorkspace,
    db: DbSession,
    v: Annotated[str | None, Query(max_length=16, description="logo version, to cache it")] = None,
    if_none_match: Annotated[str | None, Header(description="the logo's ETag")] = None,
) -> Response:
    image = use_cases.logo_image(_repo(db, context))
    etag = f'"{image.sha}"'
    # A versioned URL never changes its bytes; any other must ask again.
    cache = "private, max-age=31536000, immutable" if v == image.sha else "private, no-cache"
    headers = {**LOGO_HEADERS, "ETag": etag, "Cache-Control": cache}
    if if_none_match == etag:
        return Response(status_code=304, headers=headers)
    return Response(content=image.data, media_type=image.mime, headers=headers)
