# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Git discovery for v2 imports, on GitHub and GitLab, without SSRF.

The repository URL is parsed once. Only https, no credentials in it, and a port only
when it is the integration's own. The host is github.com for GitHub; for GitLab it is
gitlab.com or the host of one of the workspace's GitLab integrations. Every call goes
through PinnedSession: the address is resolved once, must be public, and is the one
called (TLS checked against the name, no redirects or proxies). The workspace's token
is sent only when scheme, host and port equal its integration's base URL.
"""

import urllib.parse
from dataclasses import dataclass

from src.integrations.infrastructure.safe_http import PinnedSession, UnsafeEndpoint
from src.shared_kernel.domain.errors import ForbiddenError, ValidationFailedError

TIMEOUT = 10
DEFAULT_BASES = {"github": "https://github.com", "gitlab": "https://gitlab.com"}
API_BASES = {"github.com": "https://api.github.com"}
session_for = PinnedSession  # the HTTP seam tests replace


@dataclass(frozen=True)
class Origin:
    """scheme://host:port of a URL, parsed once."""

    host: str
    port: int

    @property
    def base(self) -> str:
        return f"https://{self.host}" + ("" if self.port == 443 else f":{self.port}")


def origin_of(url: str | None) -> Origin:
    parts = urllib.parse.urlsplit(url or "")
    host = (parts.hostname or "").lower().rstrip(".")
    if parts.scheme != "https" or not host or parts.username or parts.password:
        raise ValidationFailedError("the repository must be an https://host/... URL", "BAD_URL")
    try:
        return Origin(host, parts.port or 443)
    except ValueError:
        raise ValidationFailedError("the repository URL has a bad port", "BAD_URL") from None


@dataclass(frozen=True)
class GitHost:
    provider: str
    origin: Origin
    token: str

    @property
    def api(self) -> str:
        if self.provider == "github":
            return API_BASES["github.com"]
        return self.origin.base + "/api/v4"

    def request(self, method: str, path: str, **kwargs):
        """The API's answer, whatever its status."""
        session = session_for(self.api)
        headers = _auth(self.provider, self.token)
        try:
            return session.request(
                method, self.api + path, headers=headers, timeout=TIMEOUT, **kwargs
            )
        except (UnsafeEndpoint, OSError) as error:
            raise ForbiddenError(
                f"{self.origin.host} is not reachable safely", "UNSAFE_HOST"
            ) from error

    def get(self, path: str, params: dict):
        """JSON of an API GET, or None on 401/403/404."""
        response = self.request("GET", path, params=params)
        if response.status_code in (401, 403, 404):
            return None
        if not response.ok:
            raise ValidationFailedError(
                f"{self.provider} answered {response.status_code}", "GIT_HOST"
            )
        return response.json()


def _auth(provider: str, token: str) -> dict:
    if not token:
        return {}
    return (
        {"Authorization": f"Bearer {token}"} if provider == "github" else {"PRIVATE-TOKEN": token}
    )


def resolve_host(provider: str, url: str | None, integrations) -> GitHost:
    """integrations: the workspace's rows of `provider` (base_url, token opened)."""
    if provider not in DEFAULT_BASES:
        raise ValidationFailedError("provider must be github or gitlab", "BAD_PROVIDER")
    wanted = origin_of(url or DEFAULT_BASES[provider])
    known = {origin_of(i.base_url or DEFAULT_BASES[provider]): i for i in integrations}
    allowed = (
        {origin_of(DEFAULT_BASES[provider]), *known}
        if provider == "gitlab"
        else {origin_of(DEFAULT_BASES["github"])}
    )
    if wanted not in allowed:
        raise ForbiddenError(
            f"{wanted.host}:{wanted.port} is not an allowed {provider} host", "UNSAFE_HOST"
        )
    match = known.get(wanted)
    return GitHost(provider, wanted, (match.token if match else "") or "")
