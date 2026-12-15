# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The SSO profile photo, fetched server-side at sign-in: one source per provider.

Google's id_token names a URL (`picture`): fetched only over https from Google's photo
host, so a forged or odd claim cannot point us anywhere else. Entra has no photo in the
id_token: Microsoft Graph serves it with the access token (delegated User.Read).
Redirects are not followed, the body is capped, and the bytes are sniffed and redrawn
like a workspace logo: PNG, JPEG or WebP only, never SVG.
"""

import re
from collections.abc import Callable
from urllib.parse import urlsplit

import httpx

from src.branding.domain.logo import sniff
from src.branding.infrastructure.logo_images import reencode
from src.identity.domain.sso import ProfilePhoto, SsoIdentity

MAX_PHOTO_BYTES = 512 * 1024
TIMEOUT_SECONDS = 5
GOOGLE_PHOTO_HOST = ".googleusercontent.com"
GRAPH_PHOTO_URL = "https://graph.microsoft.com/v1.0/me/photos/96x96/$value"
_GOOGLE_SIZE = re.compile(r"=s\d+(-c)?$")


class PhotoTooLargeError(Exception):
    """The provider answered more than MAX_PHOTO_BYTES."""


def google_photo_url(picture: str | None) -> str | None:
    """picture at 128 px, or None unless it is https on Google's photo host."""
    if not picture:
        return None
    parts = urlsplit(picture)
    host = parts.hostname or ""
    plain = parts.username is None and parts.port in (None, 443)
    if parts.scheme != "https" or not plain or not host.endswith(GOOGLE_PHOTO_HOST):
        return None
    return _GOOGLE_SIZE.sub("", picture) + "=s128-c"


def read_capped(client: httpx.Client, url: str, headers: dict[str, str]) -> bytes | None:
    """The body of a 200, None for anything else; past the cap it raises."""
    with client.stream("GET", url, headers=headers) as response:
        if response.status_code != 200:  # 404 = no photo; 3xx is never followed
            return None
        body = bytearray()
        for chunk in response.iter_bytes():
            body += chunk
            if len(body) > MAX_PHOTO_BYTES:
                raise PhotoTooLargeError
    return bytes(body)


def _google(client: httpx.Client, identity: SsoIdentity, _access_token: str) -> bytes | None:
    url = google_photo_url(identity.picture)
    return read_capped(client, url, {}) if url else None


def _entra(client: httpx.Client, _identity: SsoIdentity, access_token: str) -> bytes | None:
    if not access_token:
        return None
    return read_capped(client, GRAPH_PHOTO_URL, {"Authorization": f"Bearer {access_token}"})


PhotoSource = Callable[[httpx.Client, SsoIdentity, str], bytes | None]
SOURCES: dict[str, PhotoSource] = {"google": _google, "entra": _entra}


def as_photo(data: bytes) -> ProfilePhoto:
    """Sniffed and redrawn from its pixels; raises when it is not PNG, JPEG or WebP."""
    mime = sniff(data)
    return ProfilePhoto(mime, reencode(data, mime))


def fetch_photo(
    provider: str,
    identity: SsoIdentity,
    access_token: str,
    transport: httpx.BaseTransport | None = None,
) -> ProfilePhoto | None:
    source = SOURCES.get(provider)
    if source is None:
        return None
    timeout = httpx.Timeout(TIMEOUT_SECONDS)
    with httpx.Client(timeout=timeout, transport=transport, follow_redirects=False) as client:
        data = source(client, identity, access_token)
    return as_photo(data) if data else None
