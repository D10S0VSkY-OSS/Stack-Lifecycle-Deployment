# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""v1 still writes users.role, users.squad and the `roles` catalogue; this keeps a
member's owner flag and bindings in step with them (doc 3.4, migration step 8).

One function for the bootstrap, a user joining default and every v1 write, so a
member's rights never depend on which path set them. The `roles` table is read here
as v1's vocabulary only; no access decision reads it.
"""

import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.engine import Connection

from config.database import Base
from src.identity.domain.legacy_roles import (
    V1_MASTER,
    LegacyGrant,
    custom_role_key,
    holds_owner_role,
    legacy_grant,
)
from src.identity.domain.permissions import ADMIN_CAPABILITY, permissions_of
from src.identity.infrastructure.models import RoleBindingRow
from src.identity.infrastructure.role_rows import (
    ensure_system_roles,
    ensure_v1_master,
    system_role_ids,
    upsert_custom_role,
)
from src.tenancy.infrastructure.legacy_rows import (
    as_list,
    default_workspace_id,
    ensure_project,
)
from src.tenancy.infrastructure.models import WorkspaceMemberRow

log = logging.getLogger(__name__)
_members = WorkspaceMemberRow.__table__
_bindings = RoleBindingRow.__table__


@dataclass(frozen=True)
class Vocabulary:
    """v1's custom roles: key -> (label, capabilities)."""

    custom: dict[str, tuple[str, list[str]]]

    @property
    def admin_keys(self) -> frozenset[str]:
        return frozenset(k for k, (_, caps) in self.custom.items() if ADMIN_CAPABILITY in caps)


def vocabulary(conn: Connection) -> Vocabulary:
    roles = Base.metadata.tables["roles"]
    rows = conn.execute(select(roles.c.key, roles.c.label, roles.c.capabilities, roles.c.builtin))
    return Vocabulary(
        {k: (label, as_list(caps)) for k, label, caps, builtin in rows if not builtin}
    )


def grant_of(vocab: Vocabulary, roles, squads) -> LegacyGrant:
    return legacy_grant(as_list(roles), as_list(squads), set(vocab.custom), vocab.admin_keys)


def _role_id(conn: Connection, workspace_id: uuid.UUID, key: str, vocab: Vocabulary):
    if key == V1_MASTER:
        return ensure_v1_master(conn, workspace_id)
    legacy = next((k for k in vocab.custom if custom_role_key(k) == key), None)
    if legacy is None:  # a system key: only the system row, never a custom namesake
        return system_role_ids(conn, workspace_id).get(key)
    label, capabilities = vocab.custom[legacy]
    return upsert_custom_role(conn, workspace_id, key, label, permissions_of(capabilities))


def _owner_flag(current: bool, roles, previous, custom) -> bool:
    """The flag follows v1's owner role only when it was added or removed, so an
    owner named through v2 survives unrelated v1 edits. previous=None: set from scratch."""
    held = holds_owner_role(as_list(roles), custom)
    if previous is None or held != holds_owner_role(as_list(previous), custom):
        return held
    return current


def sync_member(
    conn: Connection,
    workspace_id: uuid.UUID,
    user_id: int,
    roles,
    squads,
    vocab: Vocabulary,
    previous=None,
) -> None:
    """Owner flag and bindings of an existing member, from its v1 strings (replaces them).

    Only in default, the one workspace v1 knew: users.role, users.squad and the roles
    catalogue are global, so they never give rights in any other workspace.
    """
    if workspace_id != default_workspace_id(conn):
        return
    member = conn.execute(
        select(_members.c.id, _members.c.is_owner).where(
            _members.c.workspace_id == workspace_id, _members.c.user_id == user_id
        )
    ).first()
    if member is None:
        return
    member_id = member.id
    ensure_system_roles(conn, workspace_id)
    grant = grant_of(vocab, roles, squads)
    conn.execute(
        _members.update()
        .where(_members.c.id == member_id)
        .values(is_owner=_owner_flag(member.is_owner, roles, previous, vocab.custom))
    )
    conn.execute(_bindings.delete().where(_bindings.c.member_id == member_id))
    resolved = {key: _role_id(conn, workspace_id, key, vocab) for key, _ in grant.bindings}
    for key in sorted(k for k, role_id in resolved.items() if role_id is None):
        log.warning("access: user %s: no role %r to bind in %s", user_id, key, workspace_id)
    wanted = {(resolved[key], squad) for key, squad in grant.bindings}
    for role_id, squad in sorted((w for w in wanted if w[0]), key=str):
        project_id = ensure_project(conn, workspace_id, squad) if squad else None
        conn.execute(
            _bindings.insert().values(member_id=member_id, role_id=role_id, project_id=project_id)
        )
    for unknown in grant.unknown:
        log.warning("access: user %s holds unknown role %r, no binding", user_id, unknown)


def sync_workspace(conn: Connection, workspace_id: uuid.UUID, holding: str | None = None) -> None:
    """Every member's bindings again; holding narrows to users with that v1 role key."""
    users = Base.metadata.tables["users"]
    rows = conn.execute(
        select(users.c.id, users.c.role, users.c.squad)
        .join(_members, _members.c.user_id == users.c.id)
        .where(_members.c.workspace_id == workspace_id)
        .order_by(users.c.id)
    ).all()
    vocab = vocabulary(conn)
    for user_id, roles, squads in rows:
        if holding is None or holding in as_list(roles):
            unchanged = roles if holding else None  # a catalogue edit never moves owner
            sync_member(conn, workspace_id, user_id, roles, squads, vocab, unchanged)
