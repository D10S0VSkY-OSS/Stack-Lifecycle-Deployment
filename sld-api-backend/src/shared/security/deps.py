# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from collections.abc import Generator

import jwt
from dependency_injector.wiring import Provide, inject
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
    OAuth2PasswordBearer,
)
from pydantic import ValidationError
from sqlalchemy.orm import Session

from config.api import settings
from config.database import SessionLocal
from src.assistant.infrastructure.delegated_caller import DELEGATED_PREFIXES, delegated_user
from src.composition.v1_workspace import resolve_v1_workspace
from src.tenancy.infrastructure.v1_scope import expect_workspace
from src.users.application.tokens import decode_access_token
from src.users.application.validator import Container
from src.users.domain import users as schemas
from src.users.infrastructure import models
from src.users.infrastructure import repositories as crud_users

# username/password flow (kept for the login form + existing clients). Optional
# so it no longer forces the password dialog as the only way to authorize.
reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/authenticate/access-token", auto_error=False
)
# Lets the Swagger "Authorize" dialog accept a raw Bearer credential pasted
# directly — a JWT access token OR a personal API key (sld_...).
bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="ApiKeyOrBearer",
    description="Paste a personal API key (sld_...) or a JWT access token.",
)


def get_db() -> Generator:
    try:
        db = SessionLocal()
        expect_workspace(db)  # tenant rows stay out of reach until the caller is known
        yield db
    finally:
        db.close()


def get_current_user(
    request: Request,
    token: str | None = Depends(reusable_oauth2),
    bearer: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    # Accept the credential from either scheme (password flow or pasted Bearer).
    token = token or (bearer.credentials if bearer else None)
    if not token:
        raise credentials_exception
    # sld-mcp on a user's behalf: workspace credential or MCP token + the delegation.
    if token.startswith(DELEGATED_PREFIXES):
        return delegated_user(db, request, token)
    # Personal API key (Authorization: Bearer sld_...) — resolve to its owner.
    if token and token.startswith("sld_"):
        key = crud_users.get_api_key_by_hash(db, token)
        if key is None:
            raise credentials_exception
        if key.role_id is not None:  # v1 cannot cap a caller to a role: v2 keys stay on v2
            raise HTTPException(status_code=403, detail="This API key works on /api/v2 only")
        user = crud_users.get_user_by_id(db, id=key.user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found")
        resolve_v1_workspace(db, request, user, key)
        crud_users.touch_api_key(db, key)
        return user
    try:
        payload = decode_access_token(data=token)
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = schemas.TokenData(username=username)
    except jwt.PyJWTError, ValidationError:
        raise credentials_exception from None
    user = crud_users.get_user_by_id(db, id=token_data.username)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    resolve_v1_workspace(db, request, user)
    return user


def get_current_active_user(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
) -> models.User:
    if not crud_users.is_active(db, current_user):
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


@inject
def validate_password(username: str, password: str, user_service=Provide[Container.user_service]):
    (result, additional_info) = user_service.validate(username, password)
    if not result:
        raise HTTPException(
            status_code=400,
            detail=f"{additional_info}",
        )
    return True


container = Container()
container.wire(modules=[__name__])
