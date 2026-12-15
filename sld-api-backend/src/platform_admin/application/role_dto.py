# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The platform role catalogue (v1 roles): system roles read-only, custom ones editable."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.identity.domain.legacy_roles import V1_PREFIX

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
_KEY = r"^[A-Za-z0-9][A-Za-z0-9_-]{1,49}$"


class PlatformRoleOut(BaseModel):
    id: str
    key: str
    label: str
    description: str | None
    capabilities: list[str]
    builtin: bool = Field(description="a system role: read-only")

    @classmethod
    def of(cls, row) -> PlatformRoleOut:
        return cls(
            id=str(row.id),
            key=row.key,
            label=row.label,
            description=row.description,
            capabilities=list(row.capabilities or []),
            builtin=bool(row.builtin),
        )


class PlatformRoleCreate(BaseModel):
    model_config = _STRICT
    key: str = Field(pattern=_KEY)
    label: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=300)
    capabilities: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("key")
    @classmethod
    def _not_v1(cls, key: str) -> str:
        if key.lower().startswith(V1_PREFIX):
            raise ValueError(f"keys starting with {V1_PREFIX} are reserved for v1 role mirrors")
        return key


class PlatformRoleUpdate(BaseModel):
    """The key stays: users and bindings point at it."""

    model_config = _STRICT
    label: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=300)
    capabilities: list[str] | None = Field(default=None, max_length=20)


class CapabilitiesOut(BaseModel):
    capabilities: list[str]
