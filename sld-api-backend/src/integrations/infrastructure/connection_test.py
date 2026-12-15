# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Best-effort connection test for an integration credential.

Each provider gets a cheap, read-only "who am I" call so an admin can confirm a
token works right after saving it. Network/HTTP errors are reported, never
raised, so the admin UI always gets a clear pass/fail.
"""

import requests

from src.integrations.infrastructure.safe_http import PinnedSession, UnsafeEndpoint

TIMEOUT = 8
DEFAULT_BASES = {
    "github": "https://api.github.com",
    "gitlab": "https://gitlab.com",
    "monday": "https://api.monday.com/v2",
}


def _ok(detail: str) -> dict:
    return {"ok": True, "detail": detail}


def _fail(detail: str) -> dict:
    return {"ok": False, "detail": detail}


def test_connection(provider: str, token: str, base_url: str | None, username: str | None) -> dict:
    """Probe through a session pinned to the checked public address of the base URL.
    The answer never carries response bodies or exception text."""
    base = base_url or DEFAULT_BASES.get(provider)
    try:
        http = PinnedSession(base) if base else None
        return _probe(provider, token, base, username, http)
    except UnsafeEndpoint:
        return _fail("The base URL must be a public https address")
    except requests.RequestException, ValueError:
        return _fail("Request failed")


def _probe(provider: str, token: str, base_url, username, http) -> dict:  # noqa: C901
    if provider == "github":
        base = (base_url or "https://api.github.com").rstrip("/")
        r = http.get(
            f"{base}/user",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
            },
            timeout=TIMEOUT,
        )
        if r.ok:
            return _ok(f"Authenticated as {r.json().get('login', 'unknown')}")
        return _fail(f"GitHub returned {r.status_code}")

    if provider == "gitlab":
        base = (base_url or "https://gitlab.com").rstrip("/")
        headers = {"PRIVATE-TOKEN": token}
        # A read_repository-only PAT (enough to clone private repos, which is all
        # this integration is used for) can't call /user — that needs api scope and
        # returns 403. Validate via the token's own metadata endpoint, which works
        # for ANY scope, and fall back to /user for older GitLab instances.
        r = http.get(f"{base}/api/v4/personal_access_tokens/self", headers=headers, timeout=TIMEOUT)
        if r.ok:
            d = r.json()
            if d.get("active", True) and not d.get("revoked", False):
                scopes = ", ".join(d.get("scopes", [])) or "n/a"
                return _ok(f"Token valid (scopes: {scopes})")
            return _fail("Token is inactive or revoked")
        r2 = http.get(f"{base}/api/v4/user", headers=headers, timeout=TIMEOUT)
        if r2.ok:
            return _ok(f"Authenticated as {r2.json().get('username', 'unknown')}")
        return _fail(f"GitLab returned {r.status_code}")

    if provider == "jira":
        if not base_url:
            return _fail("Jira requires a base_url (e.g. https://org.atlassian.net)")
        base = base_url.rstrip("/")
        # Jira Cloud uses HTTP basic auth with email + API token.
        auth = (username, token) if username else None
        headers = {"Accept": "application/json"}
        if not auth:
            headers["Authorization"] = f"Bearer {token}"
        r = http.get(f"{base}/rest/api/3/myself", headers=headers, auth=auth, timeout=TIMEOUT)
        if r.ok:
            return _ok(f"Authenticated as {r.json().get('displayName', 'unknown')}")
        return _fail(f"Jira returned {r.status_code}")

    if provider == "monday":
        base = (base_url or "https://api.monday.com/v2").rstrip("/")
        r = http.post(
            base,
            headers={"Authorization": token, "Content-Type": "application/json"},
            json={"query": "{ me { id name } }"},
            timeout=TIMEOUT,
        )
        if r.ok and not r.json().get("errors"):
            me = r.json().get("data", {}).get("me", {})
            return _ok(f"Authenticated as {me.get('name', 'unknown')}")
        return _fail(f"monday.com returned {r.status_code}")

    if provider == "grafana":
        if not base_url:
            return _fail("Grafana requires a base_url (e.g. https://grafana.company.com)")
        r = http.get(
            f"{base_url.rstrip('/')}/api/org",
            headers={"Authorization": f"Bearer {token}"},
            timeout=TIMEOUT,
        )
        if r.ok:
            return _ok(f"Connected to org '{r.json().get('name', 'unknown')}'")
        return _fail(f"Grafana returned {r.status_code}")

    if provider == "c3x":
        # Self-hosted C3X cost engine: "test" doubles as "refresh/validate the
        # pricing source". With a base_url we ping it; otherwise we just confirm
        # the config is stored. Reachable (<500) counts as a pass.
        if not base_url:
            return _ok("Pricing config stored") if token else _fail("Set the C3X base URL or token")
        r = http.get(
            base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {token}"} if token else {},
            timeout=TIMEOUT,
        )
        return (
            _ok(f"C3X reachable, pricing source OK ({r.status_code})")
            if r.status_code < 500
            else _fail(f"C3X returned {r.status_code}")
        )

    if provider == "agent":
        # Generic API key: we can only confirm it is present.
        return _ok("Stored") if token else _fail("Empty token")

    return _fail(f"Unknown provider {provider}")
