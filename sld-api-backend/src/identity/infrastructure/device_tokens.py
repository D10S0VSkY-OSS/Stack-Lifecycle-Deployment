# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Known devices: after a sign-in the BFF keeps a signed token in an httpOnly cookie, so
that device is limited on its own budget, never by the account-wide rate that
distributed guessing triggers. Stateless: HMAC over (account, device id, expiry,
credential stamp). The stamp is derived from the current password hash, so changing or
resetting the password (an SSO link replaces it too) revokes every device token."""

import base64
import hashlib
import hmac
import json
import secrets
import time

DEVICE_HEADER = "x-device-token"
DEVICE_TTL_SECONDS = 90 * 24 * 3600
_CONTEXT = b"sld-login-device:"


def _sign(key: str, payload: bytes) -> str:
    digest = hmac.new(_CONTEXT + key.encode(), payload, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def credential_stamp(key: str, password_hash: str) -> str:
    return _sign(key, b"stamp:" + password_hash.encode())[:16]


def issue(key: str, account: str, stamp: str, now: float | None = None) -> str:
    claims = {"a": account.lower(), "d": secrets.token_urlsafe(12), "s": stamp}
    claims["e"] = int((time.time() if now is None else now) + DEVICE_TTL_SECONDS)
    payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    return f"{payload}.{_sign(key, payload.encode())}"


def device_of(
    key: str, token: str | None, account: str, stamp: str | None, now: float | None = None
) -> str | None:
    """The device id when the token is ours, unexpired, for this account and its current
    password; else None."""
    payload, _, signature = (token or "").partition(".")
    if not payload or not hmac.compare_digest(signature, _sign(key, payload.encode())):
        return None
    try:
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except ValueError:
        return None
    fresh = isinstance(claims, dict) and claims.get("e", 0) > (time.time() if now is None else now)
    ours = fresh and claims.get("a") == account.lower()
    current = bool(stamp) and hmac.compare_digest(str(claims.get("s", "")), stamp or "")
    return claims.get("d") if ours and current else None
