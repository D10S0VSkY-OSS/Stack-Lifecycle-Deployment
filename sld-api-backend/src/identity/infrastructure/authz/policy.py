# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""One workspace's Casbin policy, built from its rows (no casbin_rule table).

p: each role's permissions over the whole workspace (`{ws}/*`), the owner's `*`, and the
auditor's deny on every write. g: each binding as `{ws}/{project|*}/{environment|*}`.
"""

import uuid
from collections import defaultdict
from pathlib import Path

import casbin
from casbin import util
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.identity.domain.permissions import FULL_ACCESS, SYSTEM_ROLES, WRITES
from src.identity.domain.scope import binding_scope, role_scope
from src.identity.infrastructure.models import RoleBindingRow, WorkspaceRoleRow
from src.tenancy.infrastructure.models import WorkspaceMemberRow

MODEL = Path(__file__).with_name("rbac_with_domains.conf")
OWNER = "role:owner"
_VETOES = {r.key for r in SYSTEM_ROLES if r.vetoes_writes}


def user_subject(user_id: int) -> str:
    return f"user:{user_id}"


def role_subject(role_id: uuid.UUID) -> str:
    # Roles live in their own namespace: a role is never mistaken for a person.
    return f"role:{role_id}"


class WorkspacePolicy:
    """Decisions for one workspace; read-only once built."""

    def __init__(self, workspace_id: uuid.UUID) -> None:
        self.workspace_id = workspace_id
        self.enforcer = casbin.Enforcer(str(MODEL))
        self.enforcer.add_named_domain_matching_func("g", util.key_match2)
        self.enforcer.add_policy(OWNER, role_scope(workspace_id), FULL_ACCESS, "allow")
        self.owners: set[int] = set()
        self.members: set[int] = set()
        self.scopes: dict[int, list[str]] = defaultdict(list)  # user -> binding scopes
        # user -> system role keys held anywhere (a custom namesake never counts)
        self.role_keys: dict[int, set[str]] = defaultdict(set)
        self.granted: dict[int, set[str]] = defaultdict(set)  # user -> allowed permissions
        self.vetoed: set[int] = set()  # users holding a read-only system role somewhere
        self._roles: dict[uuid.UUID, tuple[str, list[str]]] = {}
        self._vetoing: set[uuid.UUID] = set()
        self._system: set[uuid.UUID] = set()

    def add_role(self, role_id: uuid.UUID, key: str, permissions: list[str], system: bool) -> None:
        self._roles[role_id] = (key, permissions)
        if system:
            self._system.add(role_id)
        if system and key in _VETOES:
            self._vetoing.add(role_id)
        where = role_scope(self.workspace_id)
        for permission in permissions:
            self.enforcer.add_policy(role_subject(role_id), where, permission, "allow")
        for permission in sorted(WRITES) if system and key in _VETOES else ():
            self.enforcer.add_policy(role_subject(role_id), where, permission, "deny")

    def add_member(self, user_id: int, is_owner: bool) -> None:
        self.members.add(user_id)
        if is_owner:
            self.owners.add(user_id)
            self._bind(user_id, OWNER, binding_scope(self.workspace_id))

    def add_binding(self, user_id: int, role_id: uuid.UUID, project_id, environment_id) -> None:
        key, permissions = self._roles[role_id]
        if role_id in self._system:
            self.role_keys[user_id].add(key)
        self.granted[user_id].update(permissions)
        if role_id in self._vetoing:
            self.vetoed.add(user_id)
        scope = binding_scope(self.workspace_id, project_id, environment_id)
        self._bind(user_id, role_subject(role_id), scope)

    def _bind(self, user_id: int, subject: str, scope: str) -> None:
        self.enforcer.add_grouping_policy(user_subject(user_id), subject, scope)
        self.scopes[user_id].append(scope)

    def allows(self, user_id: int, scope: str, permission: str) -> bool:
        return bool(self.enforcer.enforce(user_subject(user_id), scope, permission))

    def role_allows(self, role_id: uuid.UUID, scope: str, permission: str) -> bool:
        return role_id in self._roles and bool(
            self.enforcer.enforce(role_subject(role_id), scope, permission)
        )

    def allows_somewhere(self, user_id: int, permission: str) -> bool:
        """Held in at least one of the user's binding scopes (deny rules included)."""
        return any(self.allows(user_id, s, permission) for s in self.scopes.get(user_id, ()))

    def places_with(self, user_id: int, permission: str) -> set[tuple]:
        """(project, environment) of each narrower binding granting permission; None = every.

        A binding is asked about its own scope, so `ws/p/dev` grants dev of p only.
        """

        def place(scope: str) -> tuple:
            _, project, environment = scope.split("/")
            return tuple(None if s == "*" else uuid.UUID(s) for s in (project, environment))

        narrower = (s for s in self.scopes.get(user_id, ()) if place(s) != (None, None))
        return {place(s) for s in narrower if self.allows(user_id, s, permission)}

    def projects_with(self, user_id: int, permission: str) -> set[uuid.UUID]:
        """Projects where a project-scoped binding grants permission over the project."""
        found = (scope.split("/")[1] for scope in self.scopes.get(user_id, ()))
        ids = {uuid.UUID(p) for p in found if p != "*"}
        where = self.workspace_id
        return {p for p in ids if self.allows(user_id, binding_scope(where, p), permission)}


def load_policy(db: Session, workspace_id: uuid.UUID) -> WorkspacePolicy:
    policy = WorkspacePolicy(workspace_id)
    roles = select(
        WorkspaceRoleRow.id,
        WorkspaceRoleRow.key,
        WorkspaceRoleRow.permissions,
        WorkspaceRoleRow.is_system,
    ).where(WorkspaceRoleRow.workspace_id == workspace_id)
    for role_id, key, permissions, system in db.execute(roles):
        policy.add_role(role_id, key, list(permissions or []), bool(system))
    members = select(WorkspaceMemberRow.user_id, WorkspaceMemberRow.is_owner).where(
        WorkspaceMemberRow.workspace_id == workspace_id
    )
    for user_id, is_owner in db.execute(members):
        policy.add_member(user_id, bool(is_owner))
    bindings = (
        select(
            WorkspaceMemberRow.user_id,
            RoleBindingRow.role_id,
            RoleBindingRow.project_id,
            RoleBindingRow.environment_id,
        )
        .join(WorkspaceMemberRow, WorkspaceMemberRow.id == RoleBindingRow.member_id)
        .where(WorkspaceMemberRow.workspace_id == workspace_id)
    )
    for user_id, role_id, project_id, environment_id in db.execute(bindings):
        policy.add_binding(user_id, role_id, project_id, environment_id)
    return policy
