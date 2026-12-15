# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""OpenID Connect code flow with PKCE, and id_token validation (RS256 against the
provider's JWKS, issuer, audience, exp, nonce)."""

import json
import logging
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode

import httpx
import jwt

from src.identity.domain.sso import ProfilePhoto, SsoIdentity, SsoRefusedError, SsoTokens
from src.identity.infrastructure.oauth.avatar import fetch_photo

CACHE_SECONDS = 3600
LEEWAY_SECONDS = 60
REQUIRED_CLAIMS = ["exp", "iat", "iss", "aud", "sub"]
log = logging.getLogger(__name__)


@dataclass
class _Cached:
    value: dict[str, Any] | None = None
    fetched_at: float = 0.0


@dataclass
class OidcProvider:
    """One provider. expected_issuer and email_verified carry what differs between them."""

    name: str
    label: str
    discovery_url: str
    client_id: str
    client_secret: str
    expected_issuer: Callable[[dict[str, Any]], str | None]
    email_verified: Callable[[dict[str, Any]], bool]
    # Whether a token without a verified email may still sign in a linked subject.
    unverified_allowed: Callable[[dict[str, Any]], bool] = lambda claims: False
    transport: httpx.BaseTransport | None = None
    scope: str = "openid profile email"
    clock: Callable[[], float] = time.time
    _discovery: _Cached = field(default_factory=_Cached, repr=False)
    _jwks: _Cached = field(default_factory=_Cached, repr=False)

    def _get(self, url: str) -> dict[str, Any]:
        with httpx.Client(timeout=10, transport=self.transport) as client:
            response = client.get(url)
        response.raise_for_status()
        return response.json()

    def _cached(self, slot: _Cached, url: str, force: bool = False) -> dict[str, Any]:
        if force or slot.value is None or self.clock() - slot.fetched_at > CACHE_SECONDS:
            slot.value, slot.fetched_at = self._get(url), self.clock()
        return slot.value

    def discovery(self) -> dict[str, Any]:
        return self._cached(self._discovery, self.discovery_url)

    def authorize_url(self, redirect_uri: str, state: str, nonce: str, challenge: str) -> str:
        query = {
            "client_id": self.client_id,
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "response_mode": "query",
            "scope": self.scope,
            "state": state,
            "nonce": nonce,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        return f"{self.discovery()['authorization_endpoint']}?{urlencode(query)}"

    def exchange_code(self, code: str, redirect_uri: str, verifier: str) -> SsoTokens:
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code_verifier": verifier,
        }
        with httpx.Client(timeout=15, transport=self.transport) as client:
            response = client.post(self.discovery()["token_endpoint"], data=data)
        body = response.json() if response.status_code == 200 else {}
        id_token, access_token = body.get("id_token"), body.get("access_token")
        if not id_token:
            raise SsoRefusedError(f"{self.label} rejected the authorization code")
        return SsoTokens(id_token, access_token if isinstance(access_token, str) else "")

    def _signing_key(self, kid: str):
        """A kid we do not know usually means the provider rotated keys: reload once."""
        uri = self.discovery()["jwks_uri"]
        for force in (False, True):
            keys = self._cached(self._jwks, uri, force).get("keys", [])
            found = next((k for k in keys if k.get("kid") == kid and k.get("kty") == "RSA"), None)
            if found:
                return jwt.PyJWK(found).key
        raise SsoRefusedError(f"{self.label} id_token signed with an unknown key")

    def claims(self, id_token: str) -> dict[str, Any]:
        try:
            header = jwt.get_unverified_header(id_token)
            if header.get("alg") != "RS256":  # no "none", no HS256 key confusion
                raise SsoRefusedError("id_token is not RS256")
            return jwt.decode(
                id_token,
                self._signing_key(header.get("kid", "")),
                algorithms=["RS256"],
                audience=self.client_id,
                leeway=LEEWAY_SECONDS,
                options={"require": REQUIRED_CLAIMS, "verify_iss": False},
            )
        except (jwt.PyJWTError, json.JSONDecodeError, httpx.HTTPError) as error:
            raise SsoRefusedError(f"{self.label} id_token is not valid: {error}") from error

    def _checked(self, id_token: str, nonce: str) -> tuple[dict[str, Any], SsoIdentity]:
        claims = self.claims(id_token)
        expected = self.expected_issuer(claims)
        if not expected or claims.get("iss") != expected:
            # Directory ids and flags only, never names or emails: enough to see why.
            shape = {k: claims.get(k) for k in ("iss", "tid", "idp", "acct")}
            log.info("sso unexpected issuer provider=%s shape=%s", self.name, shape)
            raise SsoRefusedError(f"{self.label} id_token has an unexpected issuer")
        if not secrets.compare_digest(str(claims.get("nonce", "")), nonce):
            raise SsoRefusedError("SSO nonce mismatch")
        email = claims.get("email")
        if not isinstance(email, str) or "@" not in email:
            raise SsoRefusedError(f"{self.label} returned no email")
        verified = self.email_verified(claims)
        picture = claims.get("picture") if isinstance(claims.get("picture"), str) else None
        identity = SsoIdentity(
            self.name, str(claims["sub"]), email.strip().lower(), claims.get("name"), verified,
            picture,
        )  # fmt: skip
        return claims, identity

    def identity(self, id_token: str, nonce: str) -> SsoIdentity:
        """For sign-in: an unverified email passes only where the provider allows it."""
        claims, identity = self._checked(id_token, nonce)
        if not identity.email_verified and not self.unverified_allowed(claims):
            raise SsoRefusedError(f"{self.label} email is not verified")
        return identity

    def identity_to_link(self, id_token: str, nonce: str) -> SsoIdentity:
        """For a signed-in user linking an account they just proved they hold: every
        token check but the email one; the email is only shown, never matched."""
        return self._checked(id_token, nonce)[1]

    def photo(self, identity: SsoIdentity, access_token: str) -> ProfilePhoto | None:
        return fetch_photo(self.name, identity, access_token, self.transport)
