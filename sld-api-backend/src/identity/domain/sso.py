# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Sign-in with an external identity provider: what it vouches for and the ports."""

import hashlib
import re
from dataclasses import dataclass, field
from typing import Protocol

from src.shared_kernel.domain.errors import UnauthenticatedError

SSO_USERNAME_PREFIX = "sso_"


def canonical_username(email: str) -> str:
    """Stable username from the verified email, namespaced so it never collides with
    a local account (existing SSO users keep theirs: same derivation as before)."""
    email = (email or "").strip().lower()
    local = re.sub(r"[^a-z0-9_.-]", "_", email.split("@")[0])[:24]
    digest = hashlib.sha1(email.encode(), usedforsecurity=False).hexdigest()[:8]
    return f"{SSO_USERNAME_PREFIX}{local}_{digest}"


class SsoRefusedError(UnauthenticatedError):
    """Every SSO failure looks the same to the caller; the reason goes to the log."""

    code = "SSO_REFUSED"


@dataclass(frozen=True)
class SsoIdentity:
    provider: str
    subject: str
    email: str  # lower case
    display_name: str | None = None
    # True only when the provider vouches the address is its owner's. An unverified
    # identity signs in only through a subject already linked; never by email.
    email_verified: bool = False
    # The provider's profile photo URL (Google's `picture`), never trusted as is.
    picture: str | None = None


@dataclass(frozen=True)
class SsoTokens:
    """What the token endpoint answered: the access token only reads the profile photo
    and is never logged or stored."""

    id_token: str
    access_token: str = field(default="", repr=False)


@dataclass(frozen=True)
class ProfilePhoto:
    mime: str  # image/png, image/jpeg or image/webp, decided by the bytes
    data: bytes = field(repr=False)


@dataclass(frozen=True)
class PendingSignIn:
    """What the start leaves for the callback, sealed by the API, kept by the BFF."""

    provider: str
    state: str
    nonce: str
    verifier: str
    return_to: str
    # Set only by the link start, from the server-side session: the user the
    # callback links to. Empty for a sign-in.
    link_user_id: str = ""


class SsoProvider(Protocol):
    name: str
    label: str

    def authorize_url(self, redirect_uri: str, state: str, nonce: str, challenge: str) -> str: ...

    def exchange_code(self, code: str, redirect_uri: str, verifier: str) -> SsoTokens:
        """The tokens for the authorization code."""
        ...

    def photo(self, identity: SsoIdentity, access_token: str) -> ProfilePhoto | None:
        """The profile photo, or None when there is none. May raise on any failure."""
        ...

    def identity(self, id_token: str, nonce: str) -> SsoIdentity: ...

    def identity_to_link(self, id_token: str, nonce: str) -> SsoIdentity:
        """Every token check but the email verification: for linking only."""
        ...


class SsoAccounts(Protocol):
    def sign_in(self, identity: SsoIdentity) -> int:
        """The user id: the linked subject's, else (verified email only) the one user with
        that email or a new pending one. Raises SsoRefusedError otherwise."""
        ...


@dataclass(frozen=True)
class LinkedIdentity:
    id: int
    provider: str
    email: str  # the one the provider showed when it was linked


class SsoLinks(Protocol):
    def link(self, user_id: int, identity: SsoIdentity) -> None:
        """Links the subject to this user; refused when another user holds it."""
        ...

    def linked(self, user_id: int) -> list[LinkedIdentity]: ...

    def unlink(self, user_id: int, link_id: int) -> None:
        """Refused when it would leave the user no way to sign in."""
        ...


class UserAvatars(Protocol):
    def save(self, user_id: int, photo: ProfilePhoto) -> None: ...


class PendingSeal(Protocol):
    def seal(self, pending: PendingSignIn) -> str: ...

    def open(self, sealed: str) -> PendingSignIn:
        """Raises SsoRefusedError when forged, tampered with or expired."""
        ...
