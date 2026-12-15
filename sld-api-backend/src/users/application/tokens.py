# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt

from config.api import settings


def decode_access_token(*, data: str):
    return jwt.decode(data, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])


class TokenCreate:
    def __init__(self, subject: str | Any, expires_delta: timedelta = None):
        self.subject = subject
        self.expires_delta = expires_delta

    def create_access_token(self) -> str:
        if self.expires_delta:
            expire = datetime.now(UTC) + self.expires_delta
        else:
            expire = datetime.now(UTC) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        to_encode = {"exp": expire, "sub": str(self.subject)}
        return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


class CheckPasswd:
    def __init__(self, plain_passwd: str, hashed_password):
        self.plain_passwd = plain_passwd
        self.hashed_password = hashed_password

    def verify_password(self) -> bool:
        # bcrypt only considers the first 72 bytes of the password.
        password = self.plain_passwd.encode("utf-8")[:72]
        hashed = self.hashed_password
        if isinstance(hashed, str):
            hashed = hashed.encode("utf-8")
        try:
            return bcrypt.checkpw(password, hashed)
        except ValueError:
            # Malformed/invalid stored hash.
            return False
