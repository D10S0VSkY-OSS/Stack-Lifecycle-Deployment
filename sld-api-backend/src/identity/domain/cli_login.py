# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Signing the CLI in through the portal (OAuth device authorization, RFC 8628).

The CLI asks for a pair of codes. The device code is its secret and only its hash is
kept; the user code is what a person reads in the terminal and confirms in the
portal, signed in as usual (SSO included). Only then does the CLI's poll get a
credential, once. Codes live ten minutes; polling faster than the interval slows down.
"""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

LIFETIME = timedelta(minutes=10)
INTERVAL_SECONDS = 5
# No vowels (no words) and nothing that reads alike (0/O, 1/I).
USER_ALPHABET = "BCDFGHJKLMNPQRSTVWXZ"
USER_LENGTH = 8

PENDING, APPROVED, DENIED, ISSUED = "pending", "approved", "denied", "issued"


@dataclass(frozen=True)
class NewGrant:
    device_code: str
    user_code: str


def digest(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def normalized(user_code: str) -> str:
    """What the person typed, without dashes, spaces or case."""
    return "".join(ch for ch in user_code.upper() if ch in USER_ALPHABET)


def new_grant() -> NewGrant:
    letters = "".join(secrets.choice(USER_ALPHABET) for _ in range(USER_LENGTH))
    return NewGrant(secrets.token_urlsafe(32), f"{letters[:4]}-{letters[4:]}")


def poll_answer(
    status: str, expires_at: datetime, last_poll: datetime | None, now: datetime
) -> str:
    """What a poll gets: pending, slow_down, expired, denied, used, or approved."""
    if status == ISSUED:
        return "used"
    if status == DENIED:
        return "denied"
    if now >= expires_at:
        return "expired"
    if status == APPROVED:
        return "approved"
    if last_poll and (now - last_poll).total_seconds() < INTERVAL_SECONDS:
        return "slow_down"
    return "pending"
