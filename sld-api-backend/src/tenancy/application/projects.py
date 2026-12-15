# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Project and environment use cases inside the request's workspace."""

from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.errors import ConflictError, NotFoundError
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.tenancy.application.ports import Places, PlaceStore
from src.tenancy.application.project_dto import (
    EnvironmentCreate,
    EnvironmentOut,
    EnvironmentUpdate,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
)
from src.tenancy.domain.project import environment_cursor
from src.tenancy.domain.workspace import ensure_slug, slug_from


def _slug(data) -> str:
    return ensure_slug(data.slug) if data.slug else slug_from(data.name)


def _found(row, what: str):
    if row is None:
        raise NotFoundError(f"{what} not found")
    return row


Visible = set | None  # project ids the caller's bindings reach; None: every project


def _reachable(row, project_of, visible: Visible, what: str):
    """Outside the caller's projects looks the same as missing; shared rows (no project)
    are reachable by anyone who may read them somewhere."""
    project_id = project_of(row) if row is not None else None
    if row is None or (visible is not None and project_id and project_id not in visible):
        raise NotFoundError(f"{what} not found")
    return row


def list_projects(
    projects: PlaceStore, request: PageRequest, visible: Visible = None
) -> PageOut[ProjectOut]:
    page = Page.of(projects.page(request, visible), request, key_of=lambda row: row.slug)
    return PageOut[ProjectOut](
        items=[ProjectOut.of(r) for r in page.items], next_cursor=page.next_cursor
    )


def create_project(projects: PlaceStore, data: ProjectCreate) -> ProjectOut:
    row = projects.create(slug=_slug(data), name=data.name, description=data.description)
    return ProjectOut.of(row)


def get_project(projects: PlaceStore, ref: str, visible: Visible = None) -> ProjectOut:
    return ProjectOut.of(_reachable(projects.find(ref), lambda r: r.id, visible, "project"))


def update_project(projects: PlaceStore, ref: str, data: ProjectUpdate) -> ProjectOut:
    row = _found(projects.find(ref), "project")
    return ProjectOut.of(projects.update(row, data.model_dump(exclude_none=True)))


def delete_project(projects: PlaceStore, ref: str) -> None:
    row = _found(projects.find(ref), "project")
    if projects.in_use(row):
        raise ConflictError("the project still has resources", "PROJECT_IN_USE")
    projects.delete(row)


def list_environments(
    environments: PlaceStore, request: PageRequest, visible: Visible = None
) -> PageOut[EnvironmentOut]:
    rows = environments.page(request, visible)
    page = Page.of(rows, request, key_of=environment_cursor)
    items = [EnvironmentOut.of(r) for r in page.items]
    return PageOut[EnvironmentOut](items=items, next_cursor=page.next_cursor)


def create_environment(
    environments: PlaceStore, projects: Places, data: EnvironmentCreate
) -> EnvironmentOut:
    """A project given by id or slug must be in this workspace; absent = shared."""
    project = _found(projects.find(data.project), "project") if data.project else None
    row = environments.create(
        slug=_slug(data),
        name=data.name,
        project_id=project.id if project else None,
        protected=data.protected,
        position=data.position,
    )
    return EnvironmentOut.of(row)


def get_environment(environments: PlaceStore, ref: str, visible: Visible = None) -> EnvironmentOut:
    row = _reachable(environments.find(ref), lambda r: r.project_id, visible, "environment")
    return EnvironmentOut.of(row)


def update_environment(
    environments: PlaceStore, ref: str, data: EnvironmentUpdate
) -> EnvironmentOut:
    row = _found(environments.find(ref), "environment")
    return EnvironmentOut.of(environments.update(row, data.model_dump(exclude_none=True)))


def delete_environment(environments: PlaceStore, ref: str) -> None:
    row = _found(environments.find(ref), "environment")
    if environments.in_use(row):
        raise ConflictError("the environment is still in use", "ENVIRONMENT_IN_USE")
    environments.delete(row)
