# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/auth/sso of /api/v2: public by necessity (the caller has no token yet); each route
is declared in PUBLIC_V2 with its reason. The BFF calls them, never the browser."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Path, Request

from config.api import settings as api_settings
from src.identity.application import sso as use_cases
from src.identity.application.sso_dto import (
    SsoCallbackIn,
    SsoProviderOut,
    SsoSessionOut,
    SsoStartIn,
    SsoStartOut,
)
from src.identity.domain.sso import PendingSeal, SsoProvider
from src.identity.infrastructure.oauth.providers import (
    SsoSettings,
    callback_uri,
    configured_providers,
)
from src.identity.infrastructure.sql_sso_accounts import SqlSsoAccounts
from src.identity.infrastructure.sql_user_avatars import SqlUserAvatars
from src.identity.infrastructure.sso_pending import FernetPendingSeal
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.users.application.tokens import TokenCreate

ProviderKey = Annotated[str, Path(description="SSO provider key, as listed")]
router = APIRouter(prefix="/auth/sso", tags=["Sign-in"], responses=error_responses(401))

PROVIDERS_PATH = "/auth/sso/providers"
START_PATH = "/auth/sso/{provider}/start"
CALLBACK_PATH = "/auth/sso/{provider}/callback"


@dataclass(frozen=True)
class SsoWiring:
    settings: SsoSettings
    providers: dict[str, SsoProvider]
    seal: PendingSeal


def sso_from_env() -> SsoWiring:
    settings = SsoSettings()
    providers = configured_providers(settings)
    return SsoWiring(settings, providers, FernetPendingSeal(api_settings.SECRET_VAULT))


def _sso(request: Request) -> SsoWiring:
    return request.app.state.sso


def _mint(user_id: int) -> str:
    return TokenCreate(user_id).create_access_token()


@router.get(
    "/providers", operation_id="list_sso_providers", summary="Sign-in providers enabled here"
)
def list_sso_providers(request: Request) -> list[SsoProviderOut]:
    return use_cases.list_providers(_sso(request).providers)


@router.post(
    "/{provider}/start", operation_id="start_sso", summary="Authorize URL and sealed pending state"
)
def start_sso(provider: ProviderKey, data: SsoStartIn, request: Request) -> SsoStartOut:
    sso = _sso(request)
    redirect = callback_uri(sso.settings, provider)
    return use_cases.start(sso.providers, sso.seal, provider, redirect, data.return_to)


@router.post(
    "/{provider}/callback",
    operation_id="finish_sso",
    summary="Exchange the code, validate the id_token, answer a session token",
)
def finish_sso(
    provider: ProviderKey, data: SsoCallbackIn, request: Request, db: DbSession
) -> SsoSessionOut:
    sso = _sso(request)
    redirect = callback_uri(sso.settings, provider)
    call = (provider, redirect, data.code, data.state, data.pending)
    accounts, avatars = SqlSsoAccounts(db, sso.settings.signup), SqlUserAvatars(db)
    token, return_to = use_cases.finish(sso.providers, sso.seal, accounts, _mint, call, avatars)
    return SsoSessionOut(access_token=token, return_to=return_to)
