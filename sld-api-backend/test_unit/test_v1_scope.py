# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""v1 sessions are scoped to one workspace: reads, writes and how the workspace is chosen."""

import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from src.composition.v1_workspace import resolve_v1_workspace
from src.dashboards.infrastructure.models import DashboardRow
from src.deploy.infrastructure.models import Deploy
from src.stacks.infrastructure.models import Stack
from src.tenancy.infrastructure.models import (
    EnvironmentRow,
    ProjectRow,
    WorkspaceMemberRow,
    WorkspaceRow,
)
from src.tenancy.infrastructure.v1_scope import (
    NOWHERE,
    SCOPE,
    WorkspaceScopeError,
    bind_workspace,
    expect_workspace,
)
from src.users.infrastructure import repositories as users
from src.users.infrastructure.models import User


@pytest.fixture
def two(sqlite_db):
    a, b = uuid.uuid4(), uuid.uuid4()
    sqlite_db.add_all(
        [WorkspaceRow(id=a, slug="a", name="A"), WorkspaceRow(id=b, slug="b", name="B")]
    )
    sqlite_db.add_all(
        [Stack(stack_name="sa", workspace_id=a), Stack(stack_name="sb", workspace_id=b)]
    )
    sqlite_db.commit()
    return a, b


def test_reads_updates_and_deletes_see_only_the_bound_workspace(sqlite_db, two):
    a, b = two
    b_stack = sqlite_db.query(Stack).filter_by(stack_name="sb").one().id
    sqlite_db.expunge_all()
    bind_workspace(sqlite_db, a)
    assert [s.stack_name for s in sqlite_db.query(Stack)] == ["sa"]
    assert sqlite_db.get(Stack, b_stack) is None
    sqlite_db.query(Stack).update({"branch": "x"})
    sqlite_db.query(Stack).delete()
    sqlite_db.commit()
    sqlite_db.info.pop(SCOPE)
    left = sqlite_db.query(Stack).all()
    assert [(s.stack_name, s.branch) for s in left] == [("sb", None)]


def test_writes_are_stamped_and_squads_map_to_projects(sqlite_db, two):
    a, b = two
    bind_workspace(sqlite_db, a)
    first = Deploy(stack_name="sa", name="vpc", squad="team", environment="dev", username="u")
    again = Deploy(stack_name="sa", name="db", squad="team", environment="dev", username="u")
    shared = Deploy(stack_name="sa", name="all", squad="*", username="u")
    sqlite_db.add_all([first, again, shared])
    sqlite_db.commit()
    assert first.workspace_id == a and first.state_key.startswith(f"ws-{a.hex}--")
    assert first.project_id and first.project_id == again.project_id
    assert first.environment_id == again.environment_id
    assert shared.project_id is None and shared.environment_id is None
    project = sqlite_db.get(ProjectRow, first.project_id)
    assert (project.workspace_id, project.slug, project.legacy_squad) == (a, "team", "team")
    assert sqlite_db.get(EnvironmentRow, first.environment_id).legacy_name == "dev"
    key = first.state_key
    first.squad = "other"
    sqlite_db.commit()
    assert first.project_id != again.project_id and first.state_key == key
    sqlite_db.add(Stack(stack_name="planted", workspace_id=b))
    with pytest.raises(WorkspaceScopeError):
        sqlite_db.commit()


def test_two_workspaces_never_share_a_state_key(sqlite_db, two):
    """The old key joined names with dashes: stack a-b squad c == stack a squad b-c."""
    keys = []
    for workspace_id, stack, squad in zip(two, ("a-b", "a"), ("c", "b-c"), strict=True):
        bind_workspace(sqlite_db, workspace_id)
        row = Deploy(stack_name=stack, name="vpc", squad=squad, environment="dev", username="u")
        sqlite_db.add(row)
        sqlite_db.commit()
        keys.append(row.state_key)
    a, b = two
    assert keys[0].startswith(f"ws-{a.hex}--") and keys[1].startswith(f"ws-{b.hex}--")
    assert keys[0] != keys[1] and "/" not in "".join(keys)


def test_unresolved_session_refuses_tenant_reads_but_not_logins(sqlite_db, make_user):
    user, _ = make_user("alice")
    expect_workspace(sqlite_db)
    assert users.get_user_by_username(sqlite_db, "alice").id == user.id
    assert users.get_api_key_by_hash(sqlite_db, "sld_nope") is None
    with pytest.raises(WorkspaceScopeError):
        sqlite_db.query(Stack).all()


def test_a_caller_without_workspace_reads_nothing_and_writes_nothing(sqlite_db, two):
    bind_workspace(sqlite_db, None)
    assert sqlite_db.query(Stack).all() == []
    sqlite_db.add(Stack(stack_name="x"))
    with pytest.raises(WorkspaceScopeError):
        sqlite_db.commit()


def _request(**headers):
    return SimpleNamespace(headers={k.lower(): v for k, v in headers.items()})


def _resolve(db, user, key=None, **headers):
    expect_workspace(db)
    resolve_v1_workspace(db, _request(**headers), user, key)
    return db.info[SCOPE]


def test_users_without_workspace_join_default_and_pending_ones_do_not(sqlite_db, make_user):
    owner, _ = make_user("owner", roles=("owner",))
    dev, _ = make_user("dev")
    pending, _ = make_user("new", roles=("pending",))
    default = _resolve(sqlite_db, owner)
    assert sqlite_db.get(WorkspaceRow, default).slug == "default"
    assert sqlite_db.query(DashboardRow).filter_by(kind="insight").count() == 1
    assert _resolve(sqlite_db, dev) == default
    owners = {m.user_id: m.is_owner for m in sqlite_db.query(WorkspaceMemberRow)}
    assert owners == {owner.id: True, dev.id: False}
    assert _resolve(sqlite_db, pending) == NOWHERE


def test_header_picks_among_several_and_strangers_get_404(sqlite_db, make_user, two):
    a, b = two
    user, _ = make_user("alice")
    for workspace_id in (a, b):
        sqlite_db.add(WorkspaceMemberRow(workspace_id=workspace_id, user_id=user.id))
    sqlite_db.commit()
    with pytest.raises(HTTPException) as several:
        _resolve(sqlite_db, user)
    assert several.value.status_code == 409
    assert _resolve(sqlite_db, user, **{"X-Workspace": "b"}) == b
    stranger = sqlite_db.query(User).filter_by(username="alice").one()
    sqlite_db.query(WorkspaceMemberRow).filter_by(workspace_id=b).delete()
    sqlite_db.commit()
    with pytest.raises(HTTPException) as hidden:
        _resolve(sqlite_db, stranger, **{"X-Workspace": "b"})
    assert hidden.value.status_code == 404


def test_an_api_key_works_in_its_own_workspace_only(sqlite_db, make_user, two):
    a, b = two
    user, _ = make_user("alice")
    sqlite_db.add_all([WorkspaceMemberRow(workspace_id=w, user_id=user.id) for w in (a, b)])
    sqlite_db.commit()
    key = SimpleNamespace(workspace_id=a)
    assert _resolve(sqlite_db, user, key) == a
    with pytest.raises(HTTPException) as other:
        _resolve(sqlite_db, user, key, **{"X-Workspace": "b"})
    assert other.value.status_code == 404
