# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Password sign-in and the first-user setup of /api/v2: public by necessity (the caller
has no token yet); each route is declared in PUBLIC_V2 with its reason. Same rules as
v1 had: the login throttle (429 with retry-after), the per-device token header, and a
setup that only ever creates the first user, while there is none."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from config.api import settings
from src.identity.infrastructure.login_throttle import LoginThrottle, login_throttle
from src.identity.infrastructure.password_login import throttled_login
from src.identity.infrastructure.setup_code import accepts, setup_code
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


class SetupState(BaseModel):
    needed: bool
    code_required: bool = False


class SetupIn(BaseModel):
    username: str | None = Field(default=None, description="admin when left out")
    password: str
    code: str | None = Field(
        default=None,
        description="from setup_code.py in the API container; a local install has none",
    )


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


@router.get(SETUP_PATH, operation_id="get_setup", summary="Whether this install has no user yet")
def get_setup(db: DbSession) -> SetupState:
    needed = not crud_users.has_users(db)
    return SetupState(needed=needed, code_required=needed and setup_code() is not None)


@router.post(
    SETUP_PATH,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_first_user",
    summary="Create the first administrator; refused once any user exists",
    responses=error_responses(400, 409),
)
def create_first_user(data: SetupIn, db: DbSession) -> SetupOut:
    crud_users.lock_first_user(db)
    if crud_users.has_users(db):
        raise HTTPException(status_code=409, detail="This install already has a user")
    if not accepts(data.code):
        raise HTTPException(status_code=403, detail="The setup code is not right")
    username = data.username or settings.INIT_USER["username"]
    deps.validate_password(username, data.password)
    user = crud_users.create_init_user(db=db, username=username, password=data.password)
    return SetupOut(id=str(user.id), username=user.username)


PUBLIC = {
    ("POST", TOKEN_PATH): "password sign-in issues the caller's first credential",
    ("GET", SETUP_PATH): "the sign-in page asks whether the first user is still missing",
    ("POST", SETUP_PATH): "a fresh install has no user to authenticate the first one",
}
