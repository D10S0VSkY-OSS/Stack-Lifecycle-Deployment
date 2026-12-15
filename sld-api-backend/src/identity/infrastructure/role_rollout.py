# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Two-phase rollout of the professional role keys.

Phase 1: every replica reads retired and current keys, and writes the retired ones, so
a replica still on the previous release never reads a built-in as an unknown role.
Phase 2: the bootstrap step rewrites the data, once the operator says (by
SLD_ROLE_KEYS_MIGRATE) that no older replica serves writes any more.
"""

import logging

from sqlalchemy import inspect, select, text
from sqlalchemy.engine import Connection

from config.api import settings
from config.database import Base
from src.identity.domain.legacy_roles import (
    canonical_roles,
    phase_one_keys,
    retired_keys_taken,
)
from src.tenancy.infrastructure.legacy_rows import default_workspace_id
from src.tenancy.infrastructure.models import WorkspaceMemberRow

log = logging.getLogger(__name__)
MIGRATION_STEP = "p10_01_professional_role_keys"
_JOINED_STEP = "p2_08_members"  # an install the bootstrap already moved to tenancy
_members = WorkspaceMemberRow.__table__


class RetiredKeyTaken(ValueError):
    """A custom role holds a retired key: role writes wait for the data migration."""


class StepDeferred(Exception):
    """A bootstrap step that must wait: not applied, tried again on the next boot."""


def _applied(conn: Connection) -> set[str]:
    if not inspect(conn).has_table("schema_steps"):
        return set()
    rows = conn.execute(text("SELECT step FROM schema_steps")).scalars()
    return set(rows)


def role_keys_migrated(conn: Connection) -> bool:
    """False only on an install the bootstrap set up whose role data is not rewritten."""
    applied = _applied(conn)
    return _JOINED_STEP not in applied or MIGRATION_STEP in applied


CATALOGUE_LOCK = 0x534C44524F4C45  # "SLDROLE": v1 role catalogue vs. v1 role writes


def lock_role_catalogue(conn: Connection) -> None:
    """Until the transaction ends, no other v1 role write or catalogue change runs."""
    if conn.dialect.name == "postgresql":
        conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": CATALOGUE_LOCK})


def _locked_custom_keys(conn: Connection) -> set[str]:
    """Custom role keys, their rows held FOR UPDATE until the write commits."""
    roles = Base.metadata.tables["roles"]
    rows = select(roles.c.key).where(roles.c.builtin.is_(False)).with_for_update()
    return set(conn.execute(rows).scalars())


def stored_role_keys(conn: Connection, roles: list[str]) -> list[str]:
    """users.role as this rollout phase stores it; checks must read this, not the input.

    Call it once, in the write's transaction, before the checks: it locks the role
    catalogue so the custom roles the checks read stay the ones the write stores
    against. The repository stores what it is given and never translates again.
    """
    lock_role_catalogue(conn)
    custom = _locked_custom_keys(conn)
    if role_keys_migrated(conn):
        return canonical_roles(roles)
    taken = retired_keys_taken(custom)
    if taken:
        raise RetiredKeyTaken(f"custom roles hold retired keys {sorted(taken)}; migrate first")
    return phase_one_keys(roles, custom)


def require_migration_allowed(conn: Connection) -> None:
    """A fresh database migrates at once; an existing one waits for the operator."""
    has_users = conn.execute(text("SELECT 1 FROM users LIMIT 1")).first() is not None
    if has_users and not settings.ROLE_KEYS_MIGRATE:
        raise StepDeferred("set SLD_ROLE_KEYS_MIGRATE=true once every replica runs this release")


def default_owners(conn: Connection) -> set[int]:
    workspace_id = default_workspace_id(conn)
    if workspace_id is None:
        return set()
    owners = select(_members.c.user_id).where(
        _members.c.workspace_id == workspace_id, _members.c.is_owner
    )
    return set(conn.execute(owners).scalars())


def audit_owners(conn: Connection, before: set[int]) -> None:
    """The rewrite must not move ownership: any change rolls the step back."""
    after = default_owners(conn)
    if after != before:
        raise RuntimeError(f"owners changed by the role rewrite: {before} -> {after}")
    log.info("roles: owner audit passed, %d owner(s) in default", len(after))
