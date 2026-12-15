# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/me/sso-identities of /api/v2: the caller links, lists and unlinks external accounts.

Closed like every route not in PUBLIC_V2; linking and unlinking need a session, never
an API key (listing does not). The BFF calls start and callback; the callback URI
is the same one sign-in registered.
"""

from typing import Annotated

from fastapi import APIRouter, Path, Request, status

from src.identity.application import sso_link as use_cases
from src.identity.application.sso_dto import LinkedIdentityOut, SsoCallbackIn, SsoStartOut
from src.identity.infrastructure.http.dependencies import CurrentPrincipal
from src.identity.infrastructure.http.sso_routes import ProviderKey, SsoWiring
from src.identity.infrastructure.oauth.providers import callback_uri
from src.identity.infrastructure.sql_sso_links import SqlSsoLinks
from src.identity.infrastructure.sql_user_avatars import SqlUserAvatars
from src.shared_kernel.infrastructure.http import DbSession, error_responses

router = APIRouter(
    prefix="/me/sso-identities", tags=["Me"], responses=error_responses(401, 403, 503)
)


def _sso(request: Request) -> SsoWiring:
    return request.app.state.sso


@router.get("", operation_id="list_my_sso_identities", summary="External accounts linked to you")
def list_my_sso_identities(principal: CurrentPrincipal, db: DbSession) -> list[LinkedIdentityOut]:
    return use_cases.list_linked(SqlSsoLinks(db), principal)


@router.post(
    "/{provider}/start",
    operation_id="start_sso_link",
    summary="Authorize URL and sealed pending state to link an account to you",
)
def start_sso_link(
    provider: ProviderKey, principal: CurrentPrincipal, request: Request
) -> SsoStartOut:
    sso = _sso(request)
    redirect = callback_uri(sso.settings, provider)
    return use_cases.start_link(sso.providers, sso.seal, provider, redirect, principal)


@router.post(
    "/{provider}/callback",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="finish_sso_link",
    summary="Exchange the code and link that account to you",
    responses=error_responses(409),
)
def finish_sso_link(
    provider: ProviderKey, data: SsoCallbackIn, principal: CurrentPrincipal, request: Request,
    db: DbSession,
) -> None:  # fmt: skip
    sso = _sso(request)
    call = (provider, callback_uri(sso.settings, provider), data.code, data.state, data.pending)
    links, avatars = SqlSsoLinks(db), SqlUserAvatars(db)
    use_cases.finish_link(sso.providers, sso.seal, links, principal, call, avatars)


@router.delete(
    "/{link_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="unlink_my_sso_identity",
    summary="Unlink an external account, unless it is your only way to sign in",
    responses=error_responses(404, 409),
)
def unlink_my_sso_identity(
    link_id: Annotated[int, Path(description="linked identity id")],
    principal: CurrentPrincipal,
    db: DbSession,
) -> None:
    use_cases.unlink(SqlSsoLinks(db), principal, link_id)
