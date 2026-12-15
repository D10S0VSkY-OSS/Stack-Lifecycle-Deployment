# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /workspaces/{ws}/integrations (v2). No secret goes out."""

from pydantic import BaseModel, ConfigDict, Field

from src.integrations.domain.provider import IntegrationProvider
from src.shared_kernel.domain.clock import utc_iso

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
Projects = Field(
    default=None, max_length=100, description="ids or slugs that may use it; empty: every one"
)


class IntegrationCreate(BaseModel):
    model_config = _STRICT
    name: str = Field(min_length=1, max_length=100)
    provider: IntegrationProvider
    base_url: str | None = Field(default=None, max_length=300)
    username: str | None = Field(default=None, max_length=200)
    token: str = Field(min_length=1, max_length=4000)
    projects: list[str] | None = Projects
    extra: dict[str, str] = Field(default_factory=dict, max_length=50)


class IntegrationUpdate(BaseModel):
    """token and extra values: omitted ones keep what is stored."""

    model_config = _STRICT
    name: str | None = Field(default=None, min_length=1, max_length=100)
    base_url: str | None = Field(default=None, max_length=300)
    username: str | None = Field(default=None, max_length=200)
    token: str | None = Field(default=None, min_length=1, max_length=4000)
    projects: list[str] | None = Projects
    extra: dict[str, str] | None = Field(default=None, max_length=50)


class IntegrationOut(BaseModel):
    id: str
    name: str
    provider: str
    base_url: str | None
    username: str | None
    projects: list[str] = Field(description="v1 squad names; ['*'] = every project")
    has_token: bool
    extra_keys: list[str] = Field(description="names of the stored extra values")
    created_at: str | None

    @classmethod
    def of(cls, row) -> IntegrationOut:
        return cls(
            id=str(row.id),
            name=row.name,
            provider=row.provider,
            base_url=row.base_url,
            username=row.username,
            projects=list(row.squad or ["*"]),
            has_token=bool(row.token),
            extra_keys=sorted((row.extra or {}).keys()),
            created_at=utc_iso(row.created_at) if row.created_at else None,
        )


class IntegrationCheckOut(BaseModel):
    ok: bool
    detail: str | None = None
