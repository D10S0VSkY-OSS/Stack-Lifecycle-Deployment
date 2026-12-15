# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""SLD as the OIDC issuer of its runs, for keyless AWS (ported from devportal's
portal_issuer.py). AWS trusts the tokens it signs, as it would a cluster's.

Off unless both SLD_OIDC_ISSUER_URL (public: AWS fetches its discovery document and
keys from there) and SLD_OIDC_SIGNING_KEY (base64 PEM, RSA >= 2048) are set.
"""

import base64
import hashlib
import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import cache

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey

from src.cloud_accounts.domain.providers import KEYLESS_AUDIENCE

ALGORITHM = "RS256"
MAX_SECONDS = 3600


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _public_jwk(key: RSAPrivateKey) -> dict[str, str]:
    numbers = key.public_key().public_numbers()
    size = (numbers.n.bit_length() + 7) // 8
    jwk = {
        "e": _b64url(numbers.e.to_bytes(3, "big").lstrip(b"\0")),
        "kty": "RSA",
        "n": _b64url(numbers.n.to_bytes(size, "big")),
    }
    # RFC 7638 thumbprint: the required members, sorted, no spaces.
    thumbprint = hashlib.sha256(json.dumps(jwk, separators=(",", ":")).encode()).digest()
    return jwk | {"kid": _b64url(thumbprint), "use": "sig", "alg": ALGORITHM}


@dataclass(frozen=True)
class RunIssuer:
    issuer: str
    key: RSAPrivateKey
    jwk: dict[str, str] = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "jwk", _public_jwk(self.key))

    @classmethod
    def from_pem_b64(cls, issuer: str, pem_b64: str) -> RunIssuer:
        key = serialization.load_pem_private_key(base64.b64decode(pem_b64), password=None)
        if not isinstance(key, RSAPrivateKey) or key.key_size < 2048:
            raise ValueError("the OIDC signing key must be RSA, 2048 bits or more")
        return cls(issuer.rstrip("/"), key)

    def token(self, subject: str, seconds: int = 3600) -> str:
        now = datetime.now(UTC)
        claims = {
            "iss": self.issuer,
            "sub": subject,
            "aud": KEYLESS_AUDIENCE,
            "iat": now,
            "nbf": now,
            "exp": now + timedelta(seconds=min(seconds, MAX_SECONDS)),
            "jti": uuid.uuid4().hex,
        }
        return jwt.encode(claims, self.key, ALGORITHM, headers={"kid": self.jwk["kid"]})

    def discovery(self) -> dict:
        return {
            "issuer": self.issuer,
            "jwks_uri": self.issuer + "/.well-known/jwks.json",
            "response_types_supported": ["id_token"],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": [ALGORITHM],
            "claims_supported": ["iss", "sub", "aud", "iat", "exp", "jti"],
        }

    def jwks(self) -> dict:
        return {"keys": [self.jwk]}


@cache
def run_issuer() -> RunIssuer | None:
    issuer = os.getenv("SLD_OIDC_ISSUER_URL", "").strip()
    key = os.getenv("SLD_OIDC_SIGNING_KEY", "").strip()
    return RunIssuer.from_pem_b64(issuer, key) if issuer and key else None
