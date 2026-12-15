# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of the tenancy API."""

from pydantic import BaseModel, ConfigDict, Field

from src.shared_kernel.domain.clock import utc_iso
from src.shared_kernel.domain.locale import Locale, effective_locale
from src.tenancy.application.project_term_dto import ProjectTermIn, ProjectTermOut
from src.tenancy.domain.cloud_view import effective_view


class WorkspaceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)
    slug: str | None = Field(default=None, max_length=40, description="derived from name if absent")
    project_term: ProjectTermIn | None = Field(default=None, description="default: project")


class WorkspaceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)


class WorkspaceOut(BaseModel):
    id: str
    slug: str
    name: str
    status: str
    created_at: str
    is_owner: bool
    project_term: ProjectTermOut = Field(description="what the UI calls a project; a label only")
    cloud_view: str = Field(description="the workspace's default deployments view")
    my_cloud_view: str | None = Field(description="the caller's override; null = the default")
    effective_cloud_view: str = Field(description="mine, else the workspace's, else unified")
    locale: str | None = Field(description="the members' default UI language; null = browser")
    my_locale: str | None = Field(description="the caller's own UI language; null = not chosen")
    effective_locale: str = Field(
        description="mine, else the workspace's, else the browser's, else es"
    )

    @classmethod
    def of(
        cls,
        row,
        is_owner: bool,
        my_view: str | None = None,
        my_locale: str | None = None,
        browser: str | None = None,
    ) -> WorkspaceOut:
        return cls(
            id=str(row.id),
            slug=row.slug,
            name=row.name,
            status=row.status,
            created_at=utc_iso(row.created_at),
            is_owner=is_owner,
            project_term=ProjectTermOut.of(row),
            cloud_view=effective_view(None, row.cloud_view),
            my_cloud_view=my_view,
            effective_cloud_view=effective_view(my_view, row.cloud_view),
            locale=row.locale,
            my_locale=my_locale,
            effective_locale=effective_locale(my_locale, row.locale, browser),
        )


class MeOut(BaseModel):
    id: str
    username: str
    fullname: str = ""
    email: str
    locale: str | None = Field(default=None, description="the UI language I picked; null = none")
    effective_locale: str = Field(default="es", description="mine, else the browser's, else es")


class MyLocaleIn(BaseModel):
    """The caller's own UI language, in every workspace; null goes back to the defaults."""

    model_config = ConfigDict(extra="forbid")
    locale: Locale | None


class MyPermissionsOut(BaseModel):
    """What the caller may do here, for the UI to hide what it cannot; routes still decide."""

    somewhere: list[str] = Field(description="permissions held in at least one scope")
    workspace: list[str] = Field(description="permissions held over the whole workspace")
