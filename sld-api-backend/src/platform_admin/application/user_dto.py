# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""User accounts as /api/v2/platform shows them: never a password hash or a token."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from src.identity.domain.legacy_roles import canonical_roles

_STRICT = ConfigDict(extra="forbid")
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Username = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Key = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Password = Annotated[str, Field(min_length=1, max_length=200)]


class PlatformUserOut(BaseModel):
    id: str
    username: str
    fullname: str | None
    email: str | None
    is_active: bool
    pending: bool = Field(description="self-registered, waiting for an admin")
    role: list[str] = Field(description="v1 role keys, today's names")
    squad: list[str] = Field(description="v1 squads; `*` is every squad")

    @classmethod
    def of(cls, row) -> PlatformUserOut:
        roles = list(row.role or [])
        return cls(
            id=str(row.id),
            username=row.username,
            fullname=row.fullname,
            email=row.email,
            is_active=bool(row.is_active),
            pending="pending" in roles,
            role=canonical_roles(roles),
            squad=list(row.squad or []),
        )


class PlatformUserCreate(BaseModel):
    model_config = _STRICT
    username: Username
    fullname: Text
    email: EmailStr
    password: Password
    role: list[Key] = Field(min_length=1, max_length=20)
    squad: list[Key] = Field(default_factory=list, max_length=100)


class PlatformUserUpdate(BaseModel):
    """Only what is sent changes; the password has its own route."""

    model_config = _STRICT
    username: Username | None = None
    fullname: Text | None = None
    email: EmailStr | None = None
    is_active: bool | None = None
    role: list[Key] | None = Field(default=None, min_length=1, max_length=20)
    squad: list[Key] | None = Field(default=None, max_length=100)


class PasswordSet(BaseModel):
    """An admin sets a user's password (the user is told out of band)."""

    model_config = _STRICT
    password: Password


class Approval(BaseModel):
    """What a pending user gets: a real role and its squads."""

    model_config = _STRICT
    role: list[Key] = Field(min_length=1, max_length=20)
    squad: list[Key] = Field(default_factory=list, max_length=100)


class OwnPasswordChange(BaseModel):
    model_config = _STRICT
    current_password: Password
    new_password: Password
