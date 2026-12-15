# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""v1 role strings (users.role, users.squad) -> owner flag and role bindings.

The same mapping serves the migration and every later v1 write, so a member's rights
never depend on which path wrote them.
"""

import logging
from collections.abc import Iterable
from dataclasses import dataclass

log = logging.getLogger(__name__)

LEGACY_OWNER = "owner"
PENDING = "pending"
ALL_SQUADS = "*"
V1_PREFIX = "v1-"  # reserved: v2 role keys cannot start with it
# v1's master without the owner flag, for custom roles with the `admin` capability. The
# dot is in neither v1 nor v2 key patterns, so no catalogue entry can take this key.
V1_MASTER = "v1.master"

# Built-in v1 keys -> system role keys. owner is the owner flag; pending is no membership.
# v1 `admin` keeps the v2 key `devops`: v2 custom roles may already be keyed `admin`.
LEGACY_SYSTEM_ROLES: dict[str, str] = {
    "admin": "devops",
    "developer": "developer",
    "service": "service",
    "viewer": "viewer",
    "auditor": "auditor",
    "finops": "finops",
}
# Retired v1 keys -> today's. Read side: old clients and rows not yet migrated keep
# working. Written back only until the data migration (rollout phase 1).
RETIRED_ROLE_KEYS: dict[str, str] = {
    "yoda": "owner",
    "darth_vader": "admin",
    "stormtrooper": "developer",
    "R2-D2": "service",
    "grogu": "viewer",
}
_PHASE_ONE_KEYS = {new: old for old, new in RETIRED_ROLE_KEYS.items()}
BUILTIN_ROLE_KEYS = frozenset({LEGACY_OWNER, *LEGACY_SYSTEM_ROLES})
NO_CUSTOM: frozenset[str] = frozenset()


def canonical_role(key: str) -> str:
    """Today's key for a retired one, for display and input (logged as deprecated).

    Access decisions read each stored key on its own (legacy_grant, holds_owner_role),
    so a custom role named like a built-in never borrows the built-in's meaning.
    """
    current = RETIRED_ROLE_KEYS.get(key)
    if current is None:
        return key
    log.warning("roles: retired v1 role key %r used, read as %r", key, current)
    return current


def canonical_roles(roles: Iterable[str] | None) -> list[str]:
    """Each key once, in order, retired keys replaced."""
    return list(dict.fromkeys(canonical_role(r) for r in roles or []))


def _is_owner_key(key: str, custom: frozenset[str]) -> bool:
    return key not in custom and RETIRED_ROLE_KEYS.get(key, key) == LEGACY_OWNER


def holds_owner_role(roles: Iterable[str] | None, custom: Iterable[str] = NO_CUSTOM) -> bool:
    """owner or its retired key; a custom role that took the name `owner` is not it."""
    custom = frozenset(custom)
    return any(_is_owner_key(r, custom) for r in roles or [])


def phase_one_keys(roles: Iterable[str], custom: Iterable[str] = NO_CUSTOM) -> list[str]:
    """What to store before the data migration: the keys replicas on the previous
    release understand, so none of them reads a built-in as unknown."""
    custom = frozenset(custom)
    return [r if {r, _PHASE_ONE_KEYS.get(r)} & custom else _PHASE_ONE_KEYS.get(r, r) for r in roles]


def retired_keys_taken(custom: Iterable[str]) -> set[str]:
    """Retired keys a custom role holds (possible only before the data migration)."""
    return set(custom) & set(RETIRED_ROLE_KEYS)


@dataclass(frozen=True)
class LegacyGrant:
    is_owner: bool
    # (role key in the workspace, squad name or None for every project)
    bindings: tuple[tuple[str, str | None], ...]
    unknown: tuple[str, ...]


def custom_role_key(legacy: str) -> str:
    """Every v1 custom role lives under its own prefix, which v2 keys may not use."""
    return f"{V1_PREFIX}{legacy}"


def _role_key(legacy: str, custom: frozenset[str]) -> str | None:
    """Each stored key on its own: a retired key is its built-in even when, before the
    data migration, a custom role holds the built-in's new name."""
    if legacy in custom:  # a custom row wins over a built-in of the same name
        return custom_role_key(legacy)
    return LEGACY_SYSTEM_ROLES.get(RETIRED_ROLE_KEYS.get(legacy, legacy))


def legacy_grant(
    roles: Iterable[str],
    squads: Iterable[str],
    custom_keys: set[str],
    admin_keys: frozenset[str] = frozenset(),
) -> LegacyGrant:
    """Only owner makes an owner. A custom role with the `admin` capability (admin_keys)
    also binds V1_MASTER workspace-wide: v1 master rights, never the owner flag."""
    custom = frozenset(custom_keys)
    held = [r for r in dict.fromkeys(roles or []) if r != PENDING]
    granting = [r for r in held if not _is_owner_key(r, custom)]
    keys = [(r, _role_key(r, custom)) for r in granting]
    names = [s for s in dict.fromkeys(squads or []) if s]
    scopes: list[str | None] = [None] if ALL_SQUADS in names else names
    master = ((V1_MASTER, None),) if admin_keys.intersection(granting) else ()
    return LegacyGrant(
        is_owner=holds_owner_role(held, custom),
        bindings=master + tuple((key, scope) for _, key in keys if key for scope in scopes),
        unknown=tuple(r for r, key in keys if key is None),
    )
