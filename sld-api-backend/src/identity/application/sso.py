# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""SSO sign-in: the API owns PKCE, state, nonce and the client secrets;
the BFF only carries the sealed pending sign-in in an HttpOnly cookie."""

import logging
import secrets
from collections.abc import Callable

from src.identity.application.sso_dto import SsoProviderOut, SsoStartOut
from src.identity.domain.pkce import new_nonce, new_pkce_pair, new_state
from src.identity.domain.return_path import safe_return_path
from src.identity.domain.sso import (
    PendingSeal,
    PendingSignIn,
    SsoAccounts,
    SsoIdentity,
    SsoProvider,
    SsoRefusedError,
    UserAvatars,
)

log = logging.getLogger(__name__)


def list_providers(providers: dict[str, SsoProvider]) -> list[SsoProviderOut]:
    return [SsoProviderOut(name=name, label=p.label) for name, p in providers.items()]


def _provider(providers: dict[str, SsoProvider], name: str) -> SsoProvider:
    found = providers.get(name)
    if found is None:
        raise SsoRefusedError(f"no sign-in with {name}")
    return found


def start(
    providers: dict[str, SsoProvider],
    seal: PendingSeal,
    name: str,
    redirect_uri: str,
    return_to: str,
    link_user_id: str = "",
) -> SsoStartOut:
    """link_user_id: the signed-in user a link flow binds to (from the session only)."""
    provider = _provider(providers, name)
    pkce = new_pkce_pair()
    pending = PendingSignIn(
        name, new_state(), new_nonce(), pkce.verifier, safe_return_path(return_to),
        link_user_id,
    )  # fmt: skip
    url = provider.authorize_url(redirect_uri, pending.state, pending.nonce, pkce.challenge)
    return SsoStartOut(authorize_url=url, pending=seal.seal(pending))


def opened(
    providers: dict[str, SsoProvider], seal: PendingSeal, name: str, state: str, sealed: str
) -> tuple[SsoProvider, PendingSignIn]:
    """The provider and the pending state, once the callback's state matches the sealed one."""
    provider = _provider(providers, name)
    pending = seal.open(sealed)
    if pending.provider != name or not secrets.compare_digest(pending.state, state):
        raise SsoRefusedError("SSO state mismatch")
    return provider, pending


def refresh_photo(
    provider: SsoProvider,
    avatars: UserAvatars,
    user_id: int,
    identity: SsoIdentity,
    access_token: str,
) -> None:
    """Best effort: a photo that does not arrive keeps the last one and never blocks."""
    try:
        photo = provider.photo(identity, access_token)
        if photo is not None:
            avatars.save(user_id, photo)
    except Exception as error:  # noqa: BLE001  any failure only costs the photo
        log.info("sso photo skipped provider=%s reason=%s", provider.name, type(error).__name__)


def finish(
    providers: dict[str, SsoProvider],
    seal: PendingSeal,
    accounts: SsoAccounts,
    mint: Callable[[int], str],
    request: tuple[str, str, str, str, str],
    avatars: UserAvatars,
) -> tuple[str, str]:
    """(access token, return path). request = (provider, redirect_uri, code, state, pending)."""
    name, redirect_uri, code, state, sealed = request
    try:
        provider, pending = opened(providers, seal, name, state, sealed)
        if pending.link_user_id:  # a link flow never signs anybody in
            raise SsoRefusedError("a link flow cannot sign in")
        tokens = provider.exchange_code(code, redirect_uri, pending.verifier)
        identity = provider.identity(tokens.id_token, pending.nonce)
        user_id = accounts.sign_in(identity)
    except SsoRefusedError as refused:
        log.info("sso refused provider=%s reason=%s", name, refused.message)
        raise SsoRefusedError("sign-in refused") from refused
    refresh_photo(provider, avatars, user_id, identity, tokens.access_token)
    return mint(user_id), safe_return_path(pending.return_to)
