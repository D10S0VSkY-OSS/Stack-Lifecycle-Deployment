# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""DTOs of a person's model connection. The secret only ever travels in."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from src.assistant.domain.connection import MAX_SECRET, ConnectionKind, ModelConnection
from src.shared_kernel.domain.clock import utc_iso


class ConnectionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: ConnectionKind
    secret: SecretStr | None = Field(
        default=None,
        max_length=MAX_SECRET,
        description="Token, key or auth.json. Omit it to keep the saved one (same kind and URL).",
    )
    model: str | None = Field(default=None, max_length=128)
    base_url: str | None = Field(default=None, max_length=300)


class ConnectionOut(BaseModel):
    configured: bool
    kind: ConnectionKind | None = None
    model: str | None = None
    base_url: str | None = None
    updated_at: str | None = None

    @classmethod
    def of(cls, found: ModelConnection | None) -> ConnectionOut:
        if found is None:
            return cls(configured=False)
        return cls(
            configured=True,
            kind=found.kind,
            model=found.model,
            base_url=found.base_url,
            updated_at=utc_iso(found.updated_at),
        )
