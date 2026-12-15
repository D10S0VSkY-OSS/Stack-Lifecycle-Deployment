# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A signed-in user links an external account to their own: same PKCE flow as sign-in,
with the user id sealed in the pending state. The callback links only to that user and
only for the session that presents it, so no one can link into somebody else's account.
"""

import logging
import secrets

from src.identity.application import sso
from src.identity.application.sso_dto import LinkedIdentityOut, SsoStartOut
from src.identity.domain.principal import Principal
from src.identity.domain.sso import (
    PendingSeal,
    SsoLinks,
    SsoProvider,
    SsoRefusedError,
    UserAvatars,
)
from src.shared_kernel.domain.errors import ForbiddenError

log = logging.getLogger(__name__)
LINK_RETURN = "/account"


def _session_user(principal: Principal) -> int:
    if principal.via_api_key:  # an API key must not grow a sign-in method
        raise ForbiddenError("sign in to link an account", "SESSION_REQUIRED")
    return principal.user_id


def start_link(
    providers: dict[str, SsoProvider],
    seal: PendingSeal,
    name: str,
    redirect_uri: str,
    principal: Principal,
) -> SsoStartOut:
    user_id = str(_session_user(principal))
    try:
        return sso.start(providers, seal, name, redirect_uri, LINK_RETURN, user_id)
    except SsoRefusedError as refused:  # 401 would read as a lost session
        raise ForbiddenError("link refused", "SSO_LINK_REFUSED") from refused


def finish_link(
    providers: dict[str, SsoProvider],
    seal: PendingSeal,
    links: SsoLinks,
    principal: Principal,
    request: tuple[str, str, str, str, str],
    avatars: UserAvatars,
) -> None:
    """request = (provider, redirect_uri, code, state, pending)."""
    name, redirect_uri, code, state, sealed = request
    user_id = _session_user(principal)
    try:
        provider, pending = sso.opened(providers, seal, name, state, sealed)
        if not secrets.compare_digest(pending.link_user_id, str(user_id)):
            raise SsoRefusedError("the link was started by another session")
        tokens = provider.exchange_code(code, redirect_uri, pending.verifier)
        identity = provider.identity_to_link(tokens.id_token, pending.nonce)
    except SsoRefusedError as refused:
        log.info("sso link refused provider=%s reason=%s", name, refused.message)
        raise ForbiddenError("link refused", "SSO_LINK_REFUSED") from refused
    links.link(user_id, identity)
    log.info("user %s linked a %s account", user_id, name)
    sso.refresh_photo(provider, avatars, user_id, identity, tokens.access_token)


def list_linked(links: SsoLinks, principal: Principal) -> list[LinkedIdentityOut]:
    found = links.linked(principal.user_id)
    return [LinkedIdentityOut(id=i.id, provider=i.provider, email=i.email) for i in found]


def unlink(links: SsoLinks, principal: Principal, link_id: int) -> None:
    links.unlink(_session_user(principal), link_id)
    log.info("user %s unlinked sso identity %s", principal.user_id, link_id)
