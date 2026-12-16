# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""HMAC-SHA256 of `timestamp.body`: the body cannot change nor be sent again later."""

import hashlib
import hmac

MAX_AGE = 300  # seconds a signed call is good for


def digest(secret: str, message: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def signature(secret: str, timestamp: str, body: bytes) -> str:
    return digest(secret, timestamp.encode() + b"." + body)


def _same(given: str, expected: str) -> bool:
    return hmac.compare_digest(given.encode(), expected.encode())


def _fresh(timestamp: str, now: float) -> bool:
    return timestamp.isascii() and timestamp.isdigit() and abs(now - int(timestamp)) <= MAX_AGE


def genuine(secret: str, headers, body: bytes, now: float) -> bool:
    """The caller knows the secret: our signature, GitHub's, GitLab's token or a bearer.
    Only ours covers the time; the others can be sent again by who captures them."""
    if given := headers.get("x-sld-signature"):
        stamp = headers.get("x-sld-timestamp", "")
        return _fresh(stamp, now) and _same(given, signature(secret, stamp, body))
    if given := headers.get("x-hub-signature-256"):
        return _same(given, digest(secret, body))
    if given := headers.get("x-gitlab-token"):
        return _same(given, secret)
    scheme, _, token = headers.get("authorization", "").partition(" ")
    return scheme.lower() == "bearer" and _same(token.strip(), secret)
