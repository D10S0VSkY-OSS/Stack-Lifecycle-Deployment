# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Bootstrap step: stored v1 role strings move to today's keys (legacy_roles).

Rewrites users.role and the `roles` catalogue; the v2 mirrors of v1 custom roles follow.
Role bindings point at role ids, so the Casbin policy needs no rewrite. Idempotent.

A custom role already holding a built-in key (say a custom `admin`) would merge into
the built-in, so it moves first to `<key>_custom`, with its holders and its v2 mirror.
"""

import logging

from sqlalchemy import select
from sqlalchemy.engine import Connection

from config.database import Base
from src.identity.domain.legacy_roles import (
    BUILTIN_ROLE_KEYS,
    RETIRED_ROLE_KEYS,
    custom_role_key,
)
from src.identity.infrastructure.legacy_access import sync_workspace
from src.identity.infrastructure.models import WorkspaceRoleRow
from src.identity.infrastructure.role_rollout import (
    audit_owners,
    default_owners,
    require_migration_allowed,
)
from src.roles.domain.entities.roles import BUILTIN_ROLES
from src.tenancy.infrastructure.legacy_rows import as_list, default_workspace_id

log = logging.getLogger(__name__)
_mirrors = WorkspaceRoleRow.__table__
# Default labels the built-ins had: replaced by today's, an admin's own label is kept.
_OLD_LABELS = {
    "owner": "Infrastructure",
    "admin": "DevOps",
    "service": "Application",
    "auditor": "Cybersecurity",
}
_RESERVED = BUILTIN_ROLE_KEYS | set(RETIRED_ROLE_KEYS)


def _catalogue():
    return Base.metadata.tables["roles"]


def _keys(conn: Connection, builtin: bool) -> set[str]:
    roles = _catalogue()
    return set(conn.execute(select(roles.c.key).where(roles.c.builtin.is_(builtin))).scalars())


def _rewrite_users(conn: Connection, rename) -> None:
    users = Base.metadata.tables["users"]
    for user_id, stored in conn.execute(select(users.c.id, users.c.role)).all():
        roles = as_list(stored)
        wanted = list(dict.fromkeys(rename(r) for r in roles))
        if wanted != roles:
            conn.execute(users.update().where(users.c.id == user_id).values(role=wanted))


def _free_key(taken: set[str], key: str) -> str:
    base = f"{RETIRED_ROLE_KEYS.get(key, key)}_custom"
    candidates = (base, *(f"{base}_{n}" for n in range(2, 100)))
    return next(c for c in candidates if c not in taken)


def _move_custom(conn: Connection, old: str, new: str) -> None:
    roles = _catalogue()
    conn.execute(roles.update().where(roles.c.key == old).values(key=new))
    _rewrite_users(conn, lambda r: new if r == old else r)
    conn.execute(
        _mirrors.update()
        .where(_mirrors.c.key == custom_role_key(old), _mirrors.c.is_system.is_(False))
        .values(key=custom_role_key(new))
    )
    log.warning("roles: custom role %r renamed %r, its key is now a built-in", old, new)


def _move_builtin(conn: Connection, old: str, new: str, present: set[str]) -> None:
    roles = _catalogue()
    if new in present:  # both exist: the old row is a leftover
        conn.execute(roles.delete().where(roles.c.key == old))
    else:
        conn.execute(roles.update().where(roles.c.key == old).values(key=new))


def _relabel(conn: Connection) -> None:
    roles = _catalogue()
    for default in (r for r in BUILTIN_ROLES if r["key"] in _OLD_LABELS):
        conn.execute(
            roles.update()
            .where(roles.c.key == default["key"], roles.c.label == _OLD_LABELS[default["key"]])
            .values(label=default["label"], description=default["description"])
        )


def retire_legacy_role_keys(conn: Connection) -> None:
    require_migration_allowed(conn)
    owners = default_owners(conn)
    taken = _keys(conn, builtin=False) | _keys(conn, builtin=True)
    for key in sorted(_keys(conn, builtin=False) & _RESERVED):
        new = _free_key(taken, key)
        taken.add(new)
        _move_custom(conn, key, new)
    builtin = _keys(conn, builtin=True)
    for old in sorted(builtin & set(RETIRED_ROLE_KEYS)):
        _move_builtin(conn, old, RETIRED_ROLE_KEYS[old], builtin)
    _relabel(conn)
    _rewrite_users(conn, lambda r: RETIRED_ROLE_KEYS.get(r, r))
    # Every other key keeps its bindings; viewer had none before (it was never valid).
    workspace_id = default_workspace_id(conn)
    if workspace_id is not None:
        sync_workspace(conn, workspace_id, holding="viewer")
    audit_owners(conn, owners)
