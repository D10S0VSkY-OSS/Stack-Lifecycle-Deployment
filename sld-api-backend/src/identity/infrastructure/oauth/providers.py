# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Google and Microsoft Entra ID, and which of them this install has configured."""

import re
from typing import Any

import httpx
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.identity.domain.sso import SsoProvider
from src.identity.infrastructure.oauth.oidc import OidcProvider

GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")
ENTRA = "https://login.microsoftonline.com"
# Tenant aliases: any directory may sign in, so the issuer follows the token's tid.
ENTRA_MULTI_TENANT = frozenset({"common", "organizations"})
# User.Read (delegated Microsoft Graph): only to read the profile photo at sign-in.
ENTRA_SCOPE = "openid profile email User.Read"
_GUID = re.compile(r"^[0-9a-f]{8}-([0-9a-f]{4}-){3}[0-9a-f]{12}$")


class SsoSettings(BaseSettings):
    """Empty values = provider disabled. Secrets only from the environment, never a file."""

    model_config = SettingsConfigDict(env_prefix="SLD_SSO_", extra="ignore")
    web_url: str = ""  # public URL of the web app; callbacks are {web_url}/auth/{name}/callback
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    entra_tenant_id: str = ""
    entra_client_id: str = ""
    entra_client_secret: SecretStr = SecretStr("")
    # false: only people who already have an account (by verified email) sign in by SSO.
    # A new user can create a workspace and run jobs, so a shared host turns this off.
    signup: bool = False


def _google_issuer(claims: dict[str, Any]) -> str | None:
    return claims.get("iss") if claims.get("iss") in GOOGLE_ISSUERS else None


def _google_verified(claims: dict[str, Any]) -> bool:
    return claims.get("email_verified") is True


def _entra_issuer(tenant: str):
    """A pinned tenant has one issuer: {ENTRA}/{tenant}/v2.0 with tid = tenant, whatever
    idp says (a member backed by a personal Microsoft account carries the consumer idp).
    Safe because an unverified email still only signs in a subject already linked.
    common/organizations take the token's own tid."""

    def expected(claims: dict[str, Any]) -> str | None:
        tid = str(claims.get("tid", ""))
        pinned = tenant not in ENTRA_MULTI_TENANT
        if not _GUID.match(tid) or (pinned and tid != tenant):
            return None
        return f"{ENTRA}/{tid}/v2.0"

    return expected


def _entra_verified(claims: dict[str, Any]) -> bool:
    """Any directory may write any address into `email`: only an email whose domain
    owner verified it (optional claim xms_edov, or email_verified) is trusted."""
    return claims.get("email_verified") is True or claims.get("xms_edov") in (True, "1", 1)


def _entra_unverified_allowed(tenant: str):
    """A pinned tenant's token (member, guest or MSA-backed) may sign in without
    xms_edov, but only as a subject already linked (SqlSsoAccounts never matches or
    provisions an unverified email)."""
    if tenant in ENTRA_MULTI_TENANT:
        return lambda claims: False
    return lambda claims: claims.get("email_verified") is not False


def google_provider(client_id: str, secret: str, transport=None) -> OidcProvider:
    discovery = f"{GOOGLE_ISSUERS[0]}/.well-known/openid-configuration"
    return OidcProvider(
        "google", "Google", discovery, client_id, secret,
        _google_issuer, _google_verified, transport=transport,
    )  # fmt: skip


def entra_provider(tenant: str, client_id: str, secret: str, transport=None) -> OidcProvider:
    discovery = f"{ENTRA}/{tenant}/v2.0/.well-known/openid-configuration"
    return OidcProvider(
        "entra", "Microsoft", discovery, client_id, secret,
        _entra_issuer(tenant.lower()), _entra_verified,
        _entra_unverified_allowed(tenant.lower()), transport,
        scope=ENTRA_SCOPE,
    )  # fmt: skip


def configured_providers(
    settings: SsoSettings, transport: httpx.BaseTransport | None = None
) -> dict[str, SsoProvider]:
    """Only providers with every value set. One configured without web_url stops startup."""
    found: dict[str, SsoProvider] = {}
    google_secret = settings.google_client_secret.get_secret_value()
    if settings.google_client_id and google_secret:
        found["google"] = google_provider(settings.google_client_id, google_secret, transport)
    entra_secret = settings.entra_client_secret.get_secret_value()
    if settings.entra_tenant_id and settings.entra_client_id and entra_secret:
        found["entra"] = entra_provider(
            settings.entra_tenant_id, settings.entra_client_id, entra_secret, transport
        )
    if found and not settings.web_url.startswith(("https://", "http://")):
        raise RuntimeError("SSO needs SLD_SSO_WEB_URL to build its redirect URIs")
    return found


def callback_uri(settings: SsoSettings, provider: str) -> str:
    """What the provider has registered; never derived from the request's Host."""
    return f"{settings.web_url.rstrip('/')}/auth/{provider}/callback"
