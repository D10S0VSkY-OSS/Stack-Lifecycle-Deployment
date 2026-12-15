# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workspace role rows on a Core connection: shared by the bootstrap, v1 and v2."""

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.engine import Connection

from src.identity.domain.legacy_roles import V1_MASTER, V1_PREFIX
from src.identity.domain.permissions import SYSTEM_ROLE_KEYS, SYSTEM_ROLES, V1_MASTER_PERMISSIONS
from src.identity.infrastructure.models import WorkspaceRoleRow
from src.shared_kernel.domain.clock import utc_now

log = logging.getLogger(__name__)
_roles = WorkspaceRoleRow.__table__


def role_ids(conn: Connection, workspace_id: uuid.UUID) -> dict[str, uuid.UUID]:
    rows = select(_roles.c.key, _roles.c.id).where(_roles.c.workspace_id == workspace_id)
    return dict(conn.execute(rows).all())


def system_role_ids(conn: Connection, workspace_id: uuid.UUID) -> dict[str, uuid.UUID]:
    """System roles only: a custom role holding a system key never stands in for one."""
    rows = select(_roles.c.key, _roles.c.id).where(
        _roles.c.workspace_id == workspace_id, _roles.c.is_system.is_(True)
    )
    return dict(conn.execute(rows).all())


def ensure_system_roles(conn: Connection, workspace_id: uuid.UUID) -> None:
    """Every workspace starts with the built-in roles (idempotent). A custom role holding a
    system key blocks it: logged, and that system role binds nobody (fail closed) until
    free_system_keys renames the custom one."""
    have, system = role_ids(conn, workspace_id), system_role_ids(conn, workspace_id)
    for key in sorted(k for k in SYSTEM_ROLE_KEYS & set(have) if k not in system):
        log.warning("roles: custom role %r of %s holds a system key", key, workspace_id)
    for role in (r for r in SYSTEM_ROLES if r.key not in have):
        conn.execute(
            _roles.insert().values(
                id=uuid.uuid4(),
                workspace_id=workspace_id,
                key=role.key,
                name=role.name,
                description=role.description,
                permissions=list(role.permissions),
                is_system=True,
                created_at=utc_now(),
            )
        )


def _free_name(taken: set[str], key: str) -> str:
    candidates = (f"{key}_custom", *(f"{key}_custom_{n}" for n in range(2, 100)))
    return next(c for c in candidates if c not in taken)


def free_system_keys(conn: Connection) -> None:
    """Step p10_02: custom roles keyed like a system role move to `<key>_custom` (ids,
    bindings and invitations follow), then every workspace gets its system roles."""
    custom = select(_roles.c.id, _roles.c.workspace_id, _roles.c.key).where(
        _roles.c.is_system.is_(False), _roles.c.key.in_(SYSTEM_ROLE_KEYS)
    )
    for role_id, workspace_id, key in conn.execute(custom).all():
        new = _free_name(set(role_ids(conn, workspace_id)), key)
        conn.execute(_roles.update().where(_roles.c.id == role_id).values(key=new))
        log.warning("roles: custom role %r of %s renamed %r", key, workspace_id, new)
    for (workspace_id,) in conn.execute(select(_roles.c.workspace_id).distinct()).all():
        ensure_system_roles(conn, workspace_id)


def ensure_v1_master(conn: Connection, workspace_id: uuid.UUID) -> uuid.UUID:
    """The v1 master role of default: read-only through v2, created on first need."""
    found = role_ids(conn, workspace_id).get(V1_MASTER)
    if found:
        return found
    new_id = uuid.uuid4()
    conn.execute(
        _roles.insert().values(
            id=new_id,
            workspace_id=workspace_id,
            key=V1_MASTER,
            name="v1 administrator",
            description="Holders of a v1 custom role with the admin capability",
            permissions=sorted(V1_MASTER_PERMISSIONS),
            is_system=True,
            created_at=utc_now(),
        )
    )
    return new_id


def upsert_custom_role(
    conn: Connection, workspace_id: uuid.UUID, key: str, name: str, permissions: list[str]
) -> uuid.UUID:
    """A custom role mirrored from v1: created on first sight, permissions kept in step.

    Only under the v1 prefix, which v2 keys cannot take: a mirror never rewrites a role
    that came from anywhere else.
    """
    if not key.startswith(V1_PREFIX):
        raise ValueError(f"{key} is not a v1 role key")
    found = role_ids(conn, workspace_id).get(key)
    if found:
        conn.execute(
            _roles.update()
            .where(_roles.c.id == found, _roles.c.is_system.is_(False))
            .values(permissions=permissions)
        )
        return found
    new_id = uuid.uuid4()
    conn.execute(
        _roles.insert().values(
            id=new_id,
            workspace_id=workspace_id,
            key=key,
            name=name[:80],
            permissions=permissions,
            is_system=False,
            created_at=utc_now(),
        )
    )
    return new_id


def refresh_v1_master(conn: Connection) -> None:
    """Step p8_04: v1 master roles made before a permission joined V1_MASTER_PERMISSIONS
    (governance:enforce) get it; nothing else changes."""
    rows = conn.execute(select(_roles.c.id, _roles.c.permissions).where(_roles.c.key == V1_MASTER))
    for role_id, held in rows.all():
        wanted = sorted(set(held or []) | V1_MASTER_PERMISSIONS)
        if wanted != sorted(held or []):
            conn.execute(_roles.update().where(_roles.c.id == role_id).values(permissions=wanted))


def refresh_system_roles(conn: Connection) -> None:
    """Built-in roles made before a permission joined their definition (deployments:power)
    get it; nothing is taken away and custom roles are left alone."""
    wanted_of = {role.key: set(role.permissions) for role in SYSTEM_ROLES}
    found = select(_roles.c.id, _roles.c.key, _roles.c.permissions).where(_roles.c.is_system)
    for role_id, key, held in conn.execute(found).all():
        wanted = sorted(set(held or []) | wanted_of.get(key, set()))
        if wanted != sorted(held or []):
            conn.execute(_roles.update().where(_roles.c.id == role_id).values(permissions=wanted))
