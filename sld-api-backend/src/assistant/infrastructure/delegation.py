# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The asking user's delegation to MCP: API-signed, short-lived, one workspace.

Carries the projects the user may read whole (`p`) and the single environments
they reach (`e`, "project/environment", `*` for every project), both
`deployments:read` as decided here by Casbin, so MCP intersects the workspace
credential with the user's own scope without a copy of the policy.
sld-mcp/tenant_scope.py reads it; keep both equal.
"""

import base64
import hashlib
import hmac
import json
import os
import time
import uuid

PREFIX = "slddu"
TTL_SECONDS = 600  # one assistant turn; a role change applies on the next one
EVERY_PROJECT = "*"


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def delegation_key() -> bytes:
    return (os.getenv("SLD_MCP_DELEGATION_KEY") or "").encode()


def _unb64(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def read(key: bytes, token: str, now: float | None = None) -> dict | None:
    """Claims {u, w, p, exp} of a valid, unexpired delegation; None otherwise."""
    parts = (token or "").split(".")
    if not key or len(parts) != 3 or parts[0] != PREFIX:
        return None
    expected = hmac.new(key, parts[1].encode(), hashlib.sha256).digest()
    try:
        if not hmac.compare_digest(_unb64(parts[2]), expected):
            return None
        claims = json.loads(_unb64(parts[1]))
    except ValueError:
        return None
    return claims if claims.get("exp", 0) > (now or time.time()) else None


def _environment(place: tuple) -> str:
    project, environment = place
    return f"{project or EVERY_PROJECT}/{environment}"


def mint(
    key: bytes,
    user_id: int,
    workspace_id: uuid.UUID,
    projects: set | None,
    places: set[tuple] = frozenset(),
) -> str:
    """projects None: every project of the workspace. places: (project or None,
    environment or None); only those naming an environment go out, as `e`."""
    scope = [EVERY_PROJECT] if projects is None else sorted(str(p) for p in projects)
    environments = sorted(_environment(p) for p in places if p[1] is not None)
    claims = {"u": user_id, "w": str(workspace_id), "p": scope, "exp": time.time() + TTL_SECONDS}
    claims |= {"e": environments} if environments else {}
    body = _b64(json.dumps(claims, separators=(",", ":")).encode())
    return f"{PREFIX}.{body}.{_b64(hmac.new(key, body.encode(), hashlib.sha256).digest())}"
