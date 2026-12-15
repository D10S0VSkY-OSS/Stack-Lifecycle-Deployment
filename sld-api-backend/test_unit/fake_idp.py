# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""An OpenID provider in an httpx.MockTransport: discovery, JWKS, token endpoint.

The token endpoint checks the PKCE S256 verifier against the challenge of the
authorize URL, as a real provider does, so a PKCE mismatch test proves something."""

import base64
import hashlib
import json
import time
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

ISSUER = "https://accounts.google.com"
KID = "fake-key-1"


class FakeIdp:
    def __init__(self, client_id: str = "client-1") -> None:
        self.client_id = client_id
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.codes: dict[str, dict] = {}  # code -> {challenge, nonce, claims}
        self.claims: dict = {}  # overrides for the next id_token
        self.signing_key = self.key
        # What Google's photo host and Microsoft Graph answer; requests seen there.
        self.photo = httpx.Response(404)
        self.photo_requests: list[httpx.Request] = []

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def jwks(self) -> dict:
        public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key()))
        return {"keys": [public | {"kid": KID, "alg": "RS256", "use": "sig"}]}

    def authorize(self, authorize_url: str, code: str = "code-1") -> str:
        """What the browser would do: sign in and come back with a code."""
        query = {k: v[0] for k, v in parse_qs(urlparse(authorize_url).query).items()}
        self.codes[code] = {"challenge": query["code_challenge"], "nonce": query["nonce"]}
        return query["state"]

    def id_token(self, nonce: str, **overrides) -> str:
        now = int(time.time())
        claims = {
            "iss": ISSUER, "aud": self.client_id, "sub": "google-sub-1", "iat": now,
            "exp": now + 300, "nonce": nonce, "email": "ana@example.com",
            "email_verified": True, "name": "Ana",
        } | self.claims | overrides  # fmt: skip
        claims = {k: v for k, v in claims.items() if v is not None}
        return jwt.encode(claims, self.signing_key, algorithm="RS256", headers={"kid": KID})

    def _token(self, request: httpx.Request) -> httpx.Response:
        form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
        grant = self.codes.pop(form.get("code", ""), None)
        verifier = form.get("code_verifier", "").encode()
        digest = base64.urlsafe_b64encode(hashlib.sha256(verifier).digest()).rstrip(b"=")
        if grant is None or digest.decode() != grant["challenge"]:
            return httpx.Response(400, json={"error": "invalid_grant"})
        tokens = {"id_token": self.id_token(grant["nonce"]), "access_token": "access-1"}
        return httpx.Response(200, json=tokens)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.url.host.endswith("googleusercontent.com") or "graph." in request.url.host:
            self.photo_requests.append(request)
            return self.photo
        if path.endswith("/.well-known/openid-configuration"):
            return httpx.Response(200, json={
                "issuer": ISSUER,
                "authorization_endpoint": "https://idp.test/authorize",
                "token_endpoint": "https://idp.test/token",
                "jwks_uri": "https://idp.test/jwks",
            })  # fmt: skip
        if path == "/jwks":
            return httpx.Response(200, json=self.jwks())
        if path == "/token":
            return self._token(request)
        return httpx.Response(404)
