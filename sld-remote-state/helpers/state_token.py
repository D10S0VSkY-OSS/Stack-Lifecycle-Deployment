# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Per-job remote-state token: HMAC over {state key, expiry}. Copy of the API's
src/deploy/domain/state_token.py (separate service, no shared package); keep them equal.

The job's IaC can read it from its backend config, so it opens only that job's
state and lock, and only until it expires. sld-remote-state checks it with the
same rule (`helpers/state_token.py` there; the test vectors keep both equal).
"""

import base64
import hashlib
import hmac
import json
import time

PREFIX = "sldst"


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _sign(key: bytes, body: str) -> str:
    return _b64(hmac.new(key, body.encode(), hashlib.sha256).digest())


def mint(key: bytes, state_key: str, ttl_seconds: int, now: float | None = None) -> str:
    claims = {"k": state_key, "exp": int((now or time.time()) + ttl_seconds)}
    body = _b64(json.dumps(claims, separators=(",", ":"), sort_keys=True).encode())
    return f"{PREFIX}.{body}.{_sign(key, body)}"


def opens(key: bytes, token: str, state_key: str, now: float | None = None) -> bool:
    """True only for an unexpired token minted for exactly this state key."""
    parts = token.split(".")
    if len(parts) != 3 or parts[0] != PREFIX:
        return False
    if not hmac.compare_digest(parts[2], _sign(key, parts[1])):
        return False
    claims = json.loads(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4)))
    fresh = claims.get("exp", 0) > (now or time.time())
    return fresh and hmac.compare_digest(str(claims.get("k", "")), state_key)
