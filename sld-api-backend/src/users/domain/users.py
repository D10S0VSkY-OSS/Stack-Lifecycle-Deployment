# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from pydantic import BaseModel, ConfigDict, EmailStr, constr

# Role vocabulary. "pending" is assigned to self-registered users (e.g. via SSO)
# who have no access until an admin grants them a real role and squad(s).
PENDING_ROLE = "pending"
# "auditor" = read-only across everything: paired with squad ["*"] it sees all
# squads/environments, and the read-only guard (main.py) blocks every
# state-changing request, so it can never take an action.
READ_ONLY_ROLE = "auditor"
# "finops" = cost/budget oversight (FinOps). May be paired with squad ["*"] to
# see spend across all squads.
FINOPS_ROLE = "finops"
SUPPORTED_ROLES = [
    "owner",
    "admin",
    "developer",
    "service",
    "viewer",
    READ_ONLY_ROLE,
    FINOPS_ROLE,
    PENDING_ROLE,
]


class UserBase(BaseModel):
    username: constr(strip_whitespace=True)


class UserCreate(UserBase):
    fullname: constr(strip_whitespace=True)
    password: str
    email: EmailStr = None
    is_active: bool = True
    squad: list[str] = []
    # Kept as sent: the write translates it once, to the exact keys it stores
    # (v1_access.stored_roles), and every check reads those.
    role: list[str] = []


class UserUpdate(UserCreate):
    pass


class PasswordReset(BaseModel):
    passwd: str

    model_config = ConfigDict(from_attributes=True)


class User(UserBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


class ApiKeyCreate(BaseModel):
    name: constr(strip_whitespace=True, min_length=1, max_length=100)


class ApiKeyResponse(BaseModel):
    id: int
    name: str
    prefix: str
    revoked: bool = False

    model_config = ConfigDict(from_attributes=True)


class ApiKeyCreated(ApiKeyResponse):
    # The plaintext key — returned only once, at creation.
    api_key: str


class Token(BaseModel):
    token_type: str
    access_token: str


class TokenData(BaseModel):
    username: str = None
