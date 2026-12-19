# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Password sign-in: under the login throttle, answered with a bearer token."""

from datetime import timedelta

import bcrypt
from fastapi import HTTPException, Request, Response
from sqlalchemy.orm import Session

from config.api import settings
from src.identity.infrastructure import device_tokens
from src.identity.infrastructure.login_throttle import LoginThrottle, checked_login, client_ip
from src.users.application.tokens import CheckPasswd, TokenCreate
from src.users.infrastructure import repositories as crud_users


def _stamp(user_db) -> str | None:
    return (
        device_tokens.credential_stamp(settings.SECRET_KEY, user_db.password) if user_db else None
    )


# An unknown name is checked against this hash too: same answer, same time, so a sign-in
# never tells whether an account exists.
_NOBODY = bcrypt.hashpw(b"nobody", bcrypt.gensalt())


def _token_for(user_db, password: str) -> dict:
    stored = user_db.password if user_db else _NOBODY
    if not CheckPasswd(password, stored).verify_password() or not user_db:
        raise HTTPException(status_code=403, detail="Incorrect username or password")
    if not user_db.is_active:
        raise HTTPException(status_code=403, detail="Inactive user")
    lifetime = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    token = TokenCreate(user_db.id, expires_delta=lifetime).create_access_token()
    return {"access_token": token, "token_type": "bearer"}


def throttled_login(
    request: Request,
    response: Response,
    throttle: LoginThrottle,
    db: Session,
    username: str,
    password: str,
) -> dict:
    """Under the throttle; a success renews this device's token in a response header."""
    user_db = crud_users.get_user_by_username(db, username=username)
    sent = request.headers.get(device_tokens.DEVICE_HEADER)
    device = device_tokens.device_of(settings.SECRET_KEY, sent, username, _stamp(user_db))
    ip = client_ip(request)
    token = checked_login(throttle, username, ip, lambda: _token_for(user_db, password), device)
    fresh = device_tokens.issue(settings.SECRET_KEY, username, _stamp(user_db))
    response.headers[device_tokens.DEVICE_HEADER] = fresh
    return token
