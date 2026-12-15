# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Turn a bearer credential (JWT access token or `sld_` API key) into a Principal."""

import jwt
from sqlalchemy.orm import Session

from src.identity.domain.principal import Principal
from src.users.application.tokens import decode_access_token
from src.users.infrastructure import repositories as users

API_KEY_PREFIX = "sld_"


def _active(user, key=None) -> Principal | None:
    if user is None or not user.is_active:
        return None
    key_workspace, key_role = (key.workspace_id, key.role_id) if key else (None, None)
    return Principal(
        user.id,
        user.username,
        user.email,
        key is not None,
        key_workspace,
        key_role,
        getattr(user, "locale", None),
        getattr(user, "fullname", None) or "",
    )


def _from_api_key(db: Session, raw: str) -> Principal | None:
    key = users.get_api_key_by_hash(db, raw)
    if key is None:
        return None
    principal = _active(users.get_user_by_id(db, id=key.user_id), key)
    if principal:
        users.touch_api_key(db, key)
    return principal


def _from_jwt(db: Session, token: str) -> Principal | None:
    try:
        subject = decode_access_token(data=token).get("sub")
    except jwt.PyJWTError:
        return None
    return _active(users.get_user_by_id(db, id=subject)) if subject else None


def resolve_principal(db: Session, token: str) -> Principal | None:
    """None for anything invalid; database errors propagate so callers fail closed."""
    if not token:
        return None
    resolve = _from_api_key if token.startswith(API_KEY_PREFIX) else _from_jwt
    return resolve(db, token)
