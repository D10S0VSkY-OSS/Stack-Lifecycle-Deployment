# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Squad and environment strings to project and environment rows, on a Core connection.

Shared by the bootstrap (data migration) and the v1 adapter (rows written through v1),
so a squad maps to the same project whichever path met it first.
"""

import json
import uuid

from sqlalchemy import Table, select
from sqlalchemy.engine import Connection

from config.database import Base
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.domain.project import ALL_SQUADS, legacy_slug, squad_names
from src.tenancy.infrastructure.models import (
    EnvironmentRow,
    ProjectRow,
    WorkspacePinRow,
    WorkspaceRow,
)

DEFAULT_SLUG = "default"
_projects = ProjectRow.__table__
_environments = EnvironmentRow.__table__


DEFAULT_PIN = "default"
_pins = WorkspacePinRow.__table__


def default_workspace_id(conn: Connection) -> uuid.UUID | None:
    """v1's tenant, by its pinned id: a workspace that merely has the slug is not it."""
    found = select(_pins.c.workspace_id).where(_pins.c.name == DEFAULT_PIN)
    return conn.execute(found).scalar()


def pin_default(conn: Connection, workspace_id: uuid.UUID) -> None:
    conn.execute(_pins.insert().values(name=DEFAULT_PIN, workspace_id=workspace_id))


def pin_legacy_default(conn: Connection) -> None:
    """Bootstrap: the `default` an older release made (by the bootstrap or v1, so with no
    creator) gets the pin once. One made through v2 by a user never does."""
    if default_workspace_id(conn) is not None:
        return
    workspaces = WorkspaceRow.__table__
    found = conn.execute(
        select(workspaces.c.id).where(
            workspaces.c.slug == DEFAULT_SLUG, workspaces.c.created_by.is_(None)
        )
    ).scalar()
    if found:
        pin_default(conn, found)


def _taken_slugs(conn: Connection, table: Table, workspace_id: uuid.UUID) -> set[str]:
    rows = select(table.c.slug).where(table.c.workspace_id == workspace_id)
    return set(conn.execute(rows).scalars())


def _adopt(conn: Connection, table: Table, workspace_id, name: str, legacy: str):
    """A row made through v2 whose slug is exactly the v1 string stands for it from now
    on, instead of a second project or environment with a suffixed slug."""
    where = [table.c.workspace_id == workspace_id, table.c.slug == name, table.c[legacy].is_(None)]
    if "project_id" in table.c:
        where.append(table.c.project_id.is_(None))
    found = conn.execute(select(table.c.id).where(*where)).scalar()
    if found:
        conn.execute(table.update().where(table.c.id == found).values({legacy: name}))
    return found


def ensure_project(conn: Connection, workspace_id: uuid.UUID, squad: str) -> uuid.UUID:
    """The project standing for squad in the workspace, created on first sight."""
    found = conn.execute(
        select(_projects.c.id).where(
            _projects.c.workspace_id == workspace_id, _projects.c.legacy_squad == squad
        )
    ).scalar()
    found = found or _adopt(conn, _projects, workspace_id, squad, "legacy_squad")
    if found:
        return found
    new_id = uuid.uuid4()
    slug = legacy_slug(squad, _taken_slugs(conn, _projects, workspace_id))
    conn.execute(
        _projects.insert().values(
            id=new_id,
            workspace_id=workspace_id,
            slug=slug,
            name=squad[:200],
            legacy_squad=squad,
            created_at=utc_now(),
        )
    )
    return new_id


def ensure_environment(conn: Connection, workspace_id: uuid.UUID, name: str) -> uuid.UUID:
    """The shared environment standing for a v1 environment string, created on first sight."""
    found = conn.execute(
        select(_environments.c.id).where(
            _environments.c.workspace_id == workspace_id, _environments.c.legacy_name == name
        )
    ).scalar()
    found = found or _adopt(conn, _environments, workspace_id, name, "legacy_name")
    if found:
        return found
    new_id = uuid.uuid4()
    shared = _environments.c.project_id.is_(None)
    taken = set(
        conn.execute(
            select(_environments.c.slug).where(_environments.c.workspace_id == workspace_id, shared)
        ).scalars()
    )
    conn.execute(
        _environments.insert().values(
            id=new_id,
            workspace_id=workspace_id,
            project_id=None,
            slug=legacy_slug(name, taken),
            name=name[:200],
            legacy_name=name,
            protected=False,
            position=0,
            created_at=utc_now(),
        )
    )
    return new_id


def fill_project_ids(conn: Connection, rows: Table) -> None:
    project = select(_projects.c.id).where(
        _projects.c.workspace_id == rows.c.workspace_id, _projects.c.legacy_squad == rows.c.squad
    )
    conn.execute(
        rows.update()
        .where(rows.c.project_id.is_(None))
        .values(project_id=project.scalar_subquery())
    )


def fill_environment_ids(conn: Connection, rows: Table) -> None:
    environment = select(_environments.c.id).where(
        _environments.c.workspace_id == rows.c.workspace_id,
        _environments.c.legacy_name == rows.c.environment,
    )
    conn.execute(
        rows.update()
        .where(rows.c.environment_id.is_(None))
        .values(environment_id=environment.scalar_subquery())
    )


def project_ids_of(conn: Connection, workspace_id: uuid.UUID, squads) -> list[str]:
    """stacks.squad_access -> project_ids: "*" means every project, stored as []."""
    names = as_list(squads)
    if ALL_SQUADS in names:
        return []
    return sorted(str(ensure_project(conn, workspace_id, n)) for n in squad_names(names))


def fill_stack_projects(conn: Connection) -> None:
    stacks = Base.metadata.tables["stacks"]
    pending = conn.execute(
        select(stacks.c.id, stacks.c.workspace_id, stacks.c.squad_access).where(
            stacks.c.project_ids.is_(None), stacks.c.workspace_id.is_not(None)
        )
    ).all()
    for stack_id, workspace_id, squads in pending:
        ids = project_ids_of(conn, workspace_id, squads)
        conn.execute(stacks.update().where(stacks.c.id == stack_id).values(project_ids=ids))


def custom_role_keys(conn: Connection) -> set[str]:
    roles = Base.metadata.tables["roles"]
    return set(conn.execute(select(roles.c.key).where(roles.c.builtin.is_(False))).scalars())


def admin_role_keys(conn: Connection) -> set[str]:
    roles = Base.metadata.tables["roles"]
    rows = conn.execute(select(roles.c.key, roles.c.capabilities)).all()
    return {key for key, capabilities in rows if "admin" in as_list(capabilities)}


def users_with_roles(conn: Connection) -> list[tuple[int, list[str]]]:
    users = Base.metadata.tables["users"]
    rows = conn.execute(select(users.c.id, users.c.role).order_by(users.c.id)).all()
    return [(user_id, as_list(roles)) for user_id, roles in rows]


def as_list(value) -> list:
    """JSON columns hold a list, but old rows can hold a bare string or its JSON text."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return [value]
    return value if isinstance(value, list) else [value] if value else []


def squads_of(conn: Connection, workspace_id: uuid.UUID, project_ids) -> frozenset[str]:
    """The v1 squad strings that stand for exactly these projects, read-only.

    A squad maps to the project holding it as legacy_squad, else to the one whose slug
    it is (ensure_project's order). A project's slug that another project holds as its
    legacy squad is dropped: it names that other project's rows.
    """
    rows = conn.execute(
        select(_projects.c.id, _projects.c.slug, _projects.c.legacy_squad).where(
            _projects.c.workspace_id == workspace_id
        )
    ).all()
    owner = {r.legacy_squad: r.id for r in rows if r.legacy_squad}
    reach = set(project_ids)
    names = ((r.id, r.legacy_squad or r.slug) for r in rows if r.id in reach)
    return frozenset(name for pid, name in names if owner.get(name, pid) == pid)


def project_of_squad(conn: Connection, workspace_id: uuid.UUID, squad: str):
    """Read-only: the project a squad string stands for (ensure_project's order), or None."""
    by_legacy = select(_projects.c.id).where(
        _projects.c.workspace_id == workspace_id, _projects.c.legacy_squad == squad
    )
    by_slug = select(_projects.c.id).where(
        _projects.c.workspace_id == workspace_id,
        _projects.c.slug == squad,
        _projects.c.legacy_squad.is_(None),
    )
    return conn.execute(by_legacy).scalar() or conn.execute(by_slug).scalar()
