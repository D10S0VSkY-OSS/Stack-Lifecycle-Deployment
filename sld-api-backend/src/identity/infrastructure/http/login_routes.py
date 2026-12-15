# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Password sign-in and the first-user setup of /api/v2: public by necessity (the caller
has no token yet); each route is declared in PUBLIC_V2 with its reason. Same rules as
v1 had: the login throttle (429 with retry-after), the per-device token header, and a
setup that only ever creates the configured first user, once."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel

from config.api import settings
from src.identity.infrastructure.login_throttle import LoginThrottle, login_throttle
from src.identity.infrastructure.password_login import throttled_login
from src.shared.security import deps
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.users.infrastructure import repositories as crud_users

router = APIRouter(tags=["Sign-in"], responses=error_responses(403, 429))

TOKEN_PATH = "/auth/token"
SETUP_PATH = "/setup"


class PasswordLoginIn(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    token_type: str
    access_token: str


class SetupIn(BaseModel):
    password: str


class SetupOut(BaseModel):
    id: str
    username: str


@router.post(TOKEN_PATH, operation_id="create_token", summary="Sign in with a password")
def create_token(
    data: PasswordLoginIn,
    request: Request,
    response: Response,
    db: DbSession,
    throttle: LoginThrottle = Depends(login_throttle),
) -> TokenOut:
    token = throttled_login(request, response, throttle, db, data.username, data.password)
    return TokenOut(**token)


@router.post(
    SETUP_PATH,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_first_user",
    summary="Create the first administrator; refused once it exists",
    responses=error_responses(400, 409),
)
def create_first_user(data: SetupIn, db: DbSession) -> SetupOut:
    username = settings.INIT_USER.get("username")
    deps.validate_password(username, data.password)
    if crud_users.get_user_by_username(db, username=username):
        raise HTTPException(status_code=409, detail="Username already registered")
    try:  # the username is unique: a concurrent setup loses on the insert
        user = crud_users.create_init_user(db=db, password=data.password)
    except Exception as err:
        db.rollback()
        raise HTTPException(status_code=409, detail="Username already registered") from err
    return SetupOut(id=str(user.id), username=user.username)


PUBLIC = {
    ("POST", TOKEN_PATH): "password sign-in issues the caller's first credential",
    ("POST", SETUP_PATH): "a fresh install has no user to authenticate the first one",
}
