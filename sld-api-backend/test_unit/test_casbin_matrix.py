# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Casbin decisions: every built-in role x binding scope x catalogue action x request scope,
against a plain-Python oracle, plus the worked requests."""

import itertools
import uuid

import pytest

from src.identity.domain.permissions import CATALOGUE, SYSTEM_ROLES, WRITES
from src.identity.domain.scope import binding_scope, request_scope
from src.identity.infrastructure.authz.access import AccessDecider, AccessUnavailableError
from src.identity.infrastructure.models import RoleBindingRow, WorkspaceRoleRow
from src.identity.infrastructure.role_rows import ensure_system_roles
from src.tenancy.infrastructure.models import WorkspaceMemberRow, WorkspaceRow

WS = uuid.uuid4()
P1, P2, E1, E2 = (uuid.uuid4() for _ in range(4))
BINDINGS = {"workspace": (None, None), "project": (P1, None), "env": (None, E1), "both": (P1, E1)}
REQUESTS = [(None, None), (P1, None), (P2, None), (P1, E1), (P1, E2), (P2, E1)]


def _covers(bound, asked) -> bool:
    return all(b is None or b == a for b, a in zip(bound, asked, strict=True))


@pytest.fixture
def policy(sqlite_db):
    """One member per (system role, binding scope), one owner (user 0)."""
    sqlite_db.add(WorkspaceRow(id=WS, slug="ws1", name="ws1"))
    sqlite_db.flush()
    ensure_system_roles(sqlite_db.connection(), WS)
    roles = {r.key: r.id for r in sqlite_db.query(WorkspaceRoleRow).filter_by(workspace_id=WS)}
    sqlite_db.add(WorkspaceMemberRow(workspace_id=WS, user_id=0, is_owner=True))
    users = {}
    for n, (role, (scope, where)) in enumerate(itertools.product(SYSTEM_ROLES, BINDINGS.items())):
        member = WorkspaceMemberRow(workspace_id=WS, user_id=n + 1)
        sqlite_db.add(member)
        sqlite_db.flush()
        project, environment = where
        sqlite_db.add(
            RoleBindingRow(
                member_id=member.id,
                role_id=roles[role.key],
                project_id=project,
                environment_id=environment,
            )
        )
        users[(role.key, scope)] = n + 1
    sqlite_db.commit()
    return AccessDecider().policy(sqlite_db, WS), users


@pytest.mark.parametrize("role", SYSTEM_ROLES, ids=lambda r: r.key)
def test_every_role_scope_and_action_matches_the_oracle(policy, role):
    decided, users = policy
    for (scope, bound), permission, asked in itertools.product(
        BINDINGS.items(), sorted(CATALOGUE), REQUESTS
    ):
        held = permission in role.permissions and not (role.vetoes_writes and permission in WRITES)
        expected = held and _covers(bound, asked)
        got = decided.allows(users[(role.key, scope)], request_scope(WS, *asked), permission)
        assert got == expected, (role.key, scope, permission, asked)


def test_the_owner_holds_everything_and_strangers_nothing(policy):
    decided, _ = policy
    for permission, asked in itertools.product(sorted(CATALOGUE) + ["*"], REQUESTS):
        assert decided.allows(0, request_scope(WS, *asked), permission)
        assert not decided.allows(999, request_scope(WS, *asked), permission)
    assert not decided.allows(0, request_scope(uuid.uuid4()), "stacks:read")  # other ws


def test_the_worked_requests_of_the_design(policy):
    decided, users = policy
    alice, bob, carol = users[("developer", "project")], users[("auditor", "workspace")], 0
    assert decided.allows(alice, request_scope(WS, P1, E1), "deployments:apply")
    assert not decided.allows(alice, request_scope(WS, P2, E1), "deployments:read")
    assert not decided.allows(bob, request_scope(WS, P1, E1), "deployments:apply")
    carol = users[("developer", "env")]
    assert not decided.allows(carol, request_scope(WS, P1, E2), "deployments:apply")
    assert decided.allows(carol, request_scope(WS, P1, E1), "deployments:apply")
    # Workspace-level actions need a workspace-wide binding.
    assert not decided.allows(alice, request_scope(WS), "deployments:read")
    assert decided.allows_somewhere(alice, "deployments:read")
    assert decided.projects_with(alice, "projects:read") == {P1}


def test_granting_needs_the_whole_scope(policy):
    decided, users = policy
    devops_p1 = users[("devops", "project")]
    assert decided.allows(devops_p1, binding_scope(WS, P1), "members:write")
    assert not decided.allows(devops_p1, binding_scope(WS), "members:write")
    assert not decided.allows(users[("devops", "env")], binding_scope(WS, P1), "members:write")


def test_a_load_error_fails_closed():
    class Broken:
        def execute(self, *_):
            raise RuntimeError("db down")

    with pytest.raises(AccessUnavailableError):
        AccessDecider().policy(Broken(), WS)


def test_the_cache_expires_and_invalidation_drops_it(sqlite_db, policy):
    now = [0.0]
    decider = AccessDecider(ttl=5.0, clock=lambda: now[0])
    first = decider.policy(sqlite_db, WS)
    assert decider.policy(sqlite_db, WS) is first
    now[0] = 6.0
    second = decider.policy(sqlite_db, WS)
    assert second is not first
    decider.invalidate(WS)
    assert decider.policy(sqlite_db, WS) is not second


def test_the_bus_drops_the_copy_another_replica_changed(sqlite_db, policy):
    from src.identity.infrastructure.authz.invalidation import CHANNEL_PREFIX, _deliver

    decider = AccessDecider()
    first = decider.policy(sqlite_db, WS)
    _deliver({"channel": f"{CHANNEL_PREFIX}{WS}".encode()}, decider.drop)
    assert decider.policy(sqlite_db, WS) is not first
