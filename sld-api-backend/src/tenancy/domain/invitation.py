# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""An invitation's token: random, shown once, stored only as its hash."""

import hashlib
import secrets
from datetime import timedelta

TOKEN_PREFIX = "sldinv_"
LIFETIME = timedelta(days=7)


def new_token() -> str:
    return TOKEN_PREFIX + secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
