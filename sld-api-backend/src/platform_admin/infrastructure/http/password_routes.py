# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""PUT /me/password of /api/v2: the caller changes their own password.

The current password is required and every attempt goes through the sign-in throttle
(its own account key, so guesses here and at the login share no budget): 429 past a
limit. A wrong current password is 403, never 401, which a client would read as a
signed-out session. An SSO-only account has no password it knows: it gets the same 403.
A session only: an API key cannot change its user's password.
"""

import logging

import bcrypt
from fastapi import APIRouter, Request, status

from src.identity.infrastructure.http.dependencies import CurrentPrincipal
from src.identity.infrastructure.login_throttle import (
    ATTEMPT_WINDOW,
    CounterFull,
    Throttled,
    _too_many,
    client_ip,
    login_throttle,
)
from src.platform_admin.application.user_dto import OwnPasswordChange
from src.platform_admin.infrastructure.v1_users import v1_rules
from src.shared.security import deps
from src.shared_kernel.domain.errors import ForbiddenError
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.users.domain.users import PasswordReset
from src.users.infrastructure import repositories as crud_users
from src.users.infrastructure.models import User

log = logging.getLogger(__name__)
router = APIRouter(tags=["Me"], responses=error_responses(401, 403, 429, 503))


def _matches(password: str, stored: str | None) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), (stored or "").encode())
    except ValueError:  # no usable hash (an SSO-only account)
        return False


def _admit(request: Request, account: str) -> None:
    throttle = login_throttle(request)
    try:
        throttle.admit(account, client_ip(request))
    except Throttled as throttled:
        raise _too_many(throttled.retry_after) from throttled
    except CounterFull as full:  # no room to count: refuse rather than not count
        raise _too_many(ATTEMPT_WINDOW) from full


@router.put(
    "/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="change_my_password",
    summary="Change your own password; the current one is required",
    responses=error_responses(422),
)
def change_password(
    data: OwnPasswordChange, principal: CurrentPrincipal, db: DbSession, request: Request
) -> None:
    user = db.get(User, principal.user_id)
    if principal.via_api_key or user is None:
        raise ForbiddenError("sign in to change your password", "SESSION_REQUIRED")
    account = f"password-change:{user.username}"
    _admit(request, account)
    if not _matches(data.current_password, user.password):
        raise ForbiddenError("the current password is not right", "WRONG_PASSWORD")
    with v1_rules():
        deps.validate_password(user.username, data.new_password)
    crud_users.password_reset(db, user.id, PasswordReset(passwd=data.new_password))
    login_throttle(request).succeeded(account, client_ip(request))
    log.info("user %s changed their password", user.id)
