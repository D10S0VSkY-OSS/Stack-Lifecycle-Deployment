# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /projects and /environments."""

from pydantic import BaseModel, ConfigDict, Field

from src.shared_kernel.domain.clock import utc_iso

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProjectCreate(BaseModel):
    model_config = _STRICT
    name: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=40, description="derived from name if absent")
    description: str | None = Field(default=None, max_length=2000)


class ProjectUpdate(BaseModel):
    """The slug stays: links and v1 squads resolve through it."""

    model_config = _STRICT
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


class ProjectOut(BaseModel):
    id: str
    slug: str
    squad: str = Field(description="the name users and integrations keep for it")
    name: str
    description: str | None
    created_at: str

    @classmethod
    def of(cls, row) -> ProjectOut:
        return cls(
            id=str(row.id),
            slug=row.slug,
            squad=row.legacy_squad or row.slug,
            name=row.name,
            description=row.description,
            created_at=utc_iso(row.created_at),
        )


class EnvironmentCreate(BaseModel):
    model_config = _STRICT
    name: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=40, description="derived from name if absent")
    project: str | None = Field(
        default=None, max_length=64, description="project id or slug; absent = every project"
    )
    protected: bool = False
    position: int = Field(default=0, ge=0, le=10_000)


class EnvironmentUpdate(BaseModel):
    model_config = _STRICT
    name: str | None = Field(default=None, min_length=1, max_length=200)
    protected: bool | None = None
    position: int | None = Field(default=None, ge=0, le=10_000)


class EnvironmentOut(BaseModel):
    id: str
    slug: str
    name: str
    project_id: str | None = Field(description="null: shared by every project")
    protected: bool
    position: int
    created_at: str

    @classmethod
    def of(cls, row) -> EnvironmentOut:
        return cls(
            id=str(row.id),
            slug=row.slug,
            name=row.name,
            project_id=str(row.project_id) if row.project_id else None,
            protected=row.protected,
            position=row.position,
            created_at=utc_iso(row.created_at),
        )
