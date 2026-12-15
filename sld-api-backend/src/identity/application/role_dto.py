# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /roles, /permissions and /members."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.identity.domain.legacy_roles import V1_PREFIX
from src.shared_kernel.domain.clock import utc_iso

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
_KEY = r"^[A-Za-z0-9][A-Za-z0-9_-]{1,49}$"


class RoleCreate(BaseModel):
    model_config = _STRICT
    key: str = Field(pattern=_KEY)
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=300)
    permissions: list[str] = Field(default_factory=list, max_length=200)

    @field_validator("key")
    @classmethod
    def _not_v1(cls, key: str) -> str:
        if key.lower().startswith(V1_PREFIX):
            raise ValueError(f"keys starting with {V1_PREFIX} are reserved for v1 roles")
        return key


class RoleUpdate(BaseModel):
    """The key stays: bindings, invitations and v1 role strings point at it."""

    model_config = _STRICT
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=300)
    permissions: list[str] | None = Field(default=None, max_length=200)


class RoleOut(BaseModel):
    id: str
    key: str
    name: str
    description: str | None
    permissions: list[str]
    is_system: bool

    @classmethod
    def of(cls, row) -> RoleOut:
        return cls(
            id=str(row.id),
            key=row.key,
            name=row.name,
            description=row.description,
            permissions=sorted(row.permissions or []),
            is_system=row.is_system,
        )


class PermissionsOut(BaseModel):
    items: list[str]


class BindingCreate(BaseModel):
    model_config = _STRICT
    role: str = Field(max_length=64, description="role id or key")
    project_id: str | None = Field(default=None, max_length=64, description="none: every one")
    environment_id: str | None = Field(default=None, max_length=64, description="none: every one")


class BindingOut(BaseModel):
    id: str
    role_id: str
    role_key: str
    project_id: str | None
    environment_id: str | None

    @classmethod
    def of(cls, row, role_key: str) -> BindingOut:
        def text(value) -> str | None:
            return str(value) if value else None

        return cls(
            id=str(row.id),
            role_id=str(row.role_id),
            role_key=role_key,
            project_id=text(row.project_id),
            environment_id=text(row.environment_id),
        )


class MemberUpdate(BaseModel):
    model_config = _STRICT
    is_owner: bool


class MemberOut(BaseModel):
    id: str
    user_id: str
    username: str
    email: str
    is_owner: bool
    joined_at: str
    bindings: list[BindingOut]

    @classmethod
    def of(cls, member, user, bindings: list[BindingOut]) -> MemberOut:
        return cls(
            id=str(member.id),
            user_id=str(member.user_id),
            username=user.username,
            email=user.email,
            is_owner=member.is_owner,
            joined_at=utc_iso(member.joined_at),
            bindings=bindings,
        )
