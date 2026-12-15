# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /api-keys. The secret is shown once; never the hash."""

from pydantic import BaseModel, ConfigDict, Field

from src.shared_kernel.domain.clock import utc_iso


class ApiKeyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    role: str | None = Field(
        default=None, max_length=64, description="role id or key; none: the key acts as you"
    )


class ApiKeyOut(BaseModel):
    id: str
    name: str
    prefix: str
    user_id: str
    role_id: str | None
    revoked: bool
    created_at: str | None
    last_used_at: str | None

    @classmethod
    def of(cls, row) -> ApiKeyOut:
        def when(moment) -> str | None:
            return utc_iso(moment) if moment else None

        return cls(
            id=str(row.id),
            name=row.name,
            prefix=row.prefix,
            user_id=str(row.user_id),
            role_id=str(row.role_id) if row.role_id else None,
            revoked=bool(row.revoked),
            created_at=when(row.created_at),
            last_used_at=when(row.last_used_at),
        )


class ApiKeyCreated(BaseModel):
    key: ApiKeyOut
    secret: str = Field(description="shown once: send it as Authorization: Bearer <secret>")
