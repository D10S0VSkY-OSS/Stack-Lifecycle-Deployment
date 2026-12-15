# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The calling user and their own UI language, the same in every workspace."""

from collections.abc import Callable

from src.identity.domain.permissions import CATALOGUE
from src.identity.domain.principal import Principal
from src.shared_kernel.domain.errors import ForbiddenError
from src.shared_kernel.domain.locale import effective_locale
from src.tenancy.application.dto import MeOut, MyLocaleIn, MyPermissionsOut
from src.tenancy.domain.workspace import WorkspaceContext

SaveLocale = Callable[[int, str | None], None]


def _me(principal: Principal, locale: str | None, browser: str | None) -> MeOut:
    return MeOut(
        id=str(principal.user_id),
        username=principal.username,
        fullname=principal.fullname,
        email=principal.email,
        locale=locale,
        effective_locale=effective_locale(locale, None, browser),
    )


def get_me(principal: Principal, browser: str | None = None) -> MeOut:
    return _me(principal, principal.locale, browser)


def update_my_locale(
    save: SaveLocale, principal: Principal, data: MyLocaleIn, browser: str | None = None
) -> MeOut:
    """A person's own setting: an API key acts for a workspace, not as its user's profile."""
    if principal.via_api_key:
        raise ForbiddenError("API keys cannot change a user's preferences", "API_KEY_NOT_ALLOWED")
    save(principal.user_id, data.locale)
    return _me(principal, data.locale, browser)


def my_permissions(context: WorkspaceContext) -> MyPermissionsOut:
    """Catalogue permissions the caller holds somewhere, and over the whole workspace."""
    somewhere = sorted(p for p in CATALOGUE if context.allows_somewhere(p))
    return MyPermissionsOut(
        somewhere=somewhere, workspace=[p for p in somewhere if context.allows(p)]
    )
