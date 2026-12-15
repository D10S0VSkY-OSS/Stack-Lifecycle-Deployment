# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The run issuer's discovery document and keys, public as OIDC requires: AWS fetches
them anonymously to verify the tokens keyless runs present. Mounted only when keyless
is configured (SLD_OIDC_ISSUER_URL must be <public origin>/api/v2/oidc)."""

from fastapi import APIRouter, Request

DISCOVERY_PATH = "/oidc/.well-known/openid-configuration"
JWKS_PATH = "/oidc/.well-known/jwks.json"
PUBLIC = {
    ("GET", DISCOVERY_PATH): "AWS reads the run issuer's discovery document anonymously",
    ("GET", JWKS_PATH): "AWS reads the run issuer's public keys anonymously",
}

router = APIRouter(tags=["Cloud accounts"])


@router.get(DISCOVERY_PATH, operation_id="get_run_issuer_discovery", summary="OIDC discovery")
def discovery(request: Request) -> dict:
    return request.app.state.run_issuer.discovery()


@router.get(JWKS_PATH, operation_id="get_run_issuer_keys", summary="OIDC public keys")
def jwks(request: Request) -> dict:
    return request.app.state.run_issuer.jwks()
