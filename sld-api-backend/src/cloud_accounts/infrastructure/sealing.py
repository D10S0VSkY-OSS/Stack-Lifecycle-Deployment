# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""An account's credentials sealed at rest with SLD's own Fernet key (SLD_SECRET_VAULT).

The key is used as is, not derived as devportal does: the migrated v1 secrets and the
worker (which decrypts per-field tokens with the same key) keep working unchanged.
"""

import json

from cryptography.fernet import Fernet

from config.api import settings


def _fernet() -> Fernet:
    return Fernet(settings.SECRET_VAULT)


def seal(credentials: dict, variables: dict) -> str | None:
    """None when there is nothing to keep (an IRSA or keyless account)."""
    if not credentials and not variables:
        return None
    payload = json.dumps({"credentials": credentials, "variables": variables})
    return _fernet().encrypt(payload.encode()).decode()


def unseal(sealed: str | None) -> tuple[dict, dict]:
    if not sealed:
        return {}, {}
    payload = json.loads(_fernet().decrypt(sealed.encode()).decode())
    return payload.get("credentials") or {}, payload.get("variables") or {}
