# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The pending sign-in, sealed with Fernet: the BFF keeps it but can neither read nor
change it, and it expires with the cookie."""

import json
from dataclasses import asdict, fields

from cryptography.fernet import Fernet, InvalidToken

from src.identity.domain.sso import PendingSignIn, SsoRefusedError

PENDING_TTL_SECONDS = 600
_FIELDS = tuple(f.name for f in fields(PendingSignIn))
_REQUIRED = tuple(name for name in _FIELDS if name != "link_user_id")


class FernetPendingSeal:
    def __init__(self, key: bytes, ttl: int = PENDING_TTL_SECONDS) -> None:
        self._fernet = Fernet(key)
        self._ttl = ttl

    def seal(self, pending: PendingSignIn) -> str:
        return self._fernet.encrypt(json.dumps(asdict(pending)).encode()).decode()

    def open(self, sealed: str) -> PendingSignIn:
        try:
            values = json.loads(self._fernet.decrypt(sealed.encode(), ttl=self._ttl))
        except (InvalidToken, ValueError) as error:
            raise SsoRefusedError("pending sign-in is missing, forged or expired") from error
        if not isinstance(values, dict) or set(values) != set(_FIELDS):
            raise SsoRefusedError("pending sign-in is malformed")
        if not all(isinstance(values[name], str) for name in _FIELDS):
            raise SsoRefusedError("pending sign-in is malformed")
        if not all(values[name] for name in _REQUIRED):
            raise SsoRefusedError("pending sign-in is malformed")
        return PendingSignIn(**values)
