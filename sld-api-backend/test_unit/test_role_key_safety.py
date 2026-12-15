# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A custom role never stands in for a built-in: system keys, phase-one writes."""

import uuid

from sqlalchemy import select

from src.composition.api_v2 import PREFIX
from src.identity.domain.legacy_roles import phase_one_keys
from src.identity.infrastructure.authz.policy import WorkspacePolicy
from src.identity.infrastructure.legacy_access import sync_member, vocabulary
from src.identity.infrastructure.models import RoleBindingRow, WorkspaceRoleRow
from src.identity.infrastructure.role_rows import free_system_keys
from src.roles.infrastructure.models import Role
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.infrastructure.bootstrap import schema_steps
from src.tenancy.infrastructure.models import WorkspaceMemberRow
from src.tenancy.infrastructure.v1_scope import SCOPE
from src.users.infrastructure.models import User
from test_unit.test_v2_platform import platform  # noqa: F401  (fixture)


def _custom_v2_role(db, workspace_id, key):
    row = WorkspaceRoleRow(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        key=key,
        name=key,
        permissions=["stacks:write", "members:write"],
        is_system=False,
    )
    db.add(row)
    return row.id


def _bound_keys(db, member_id):
    rows = (
        select(WorkspaceRoleRow.key, WorkspaceRoleRow.is_system)
        .join(RoleBindingRow, RoleBindingRow.role_id == WorkspaceRoleRow.id)
        .where(RoleBindingRow.member_id == member_id)
    )
    return set(db.execute(rows).all())


def test_a_custom_v2_role_keyed_like_a_system_role_never_gets_v1_holders(v1_db):
    workspace_id = v1_db.info[SCOPE]
    custom_id = _custom_v2_role(v1_db, workspace_id, "viewer")
    user = User(username="u", fullname="u", email="u@x.io", password="x", role=[], squad=[])
    v1_db.add(user)
    v1_db.flush()
    member = WorkspaceMemberRow(workspace_id=workspace_id, user_id=user.id, is_owner=False)
    v1_db.add(member)
    v1_db.flush()
    conn = v1_db.connection()
    from src.tenancy.infrastructure.legacy_rows import pin_default

    pin_default(conn, workspace_id)
    sync_member(conn, workspace_id, user.id, ["viewer"], ["squad1"], vocabulary(conn))
    assert ("viewer", False) not in _bound_keys(v1_db, member.id)  # fail closed
    free_system_keys(conn)
    assert v1_db.get(WorkspaceRoleRow, custom_id).key == "viewer_custom"
    sync_member(conn, workspace_id, user.id, ["viewer"], ["squad1"], vocabulary(conn))
    assert _bound_keys(v1_db, member.id) == {("viewer", True)}


def test_the_policy_reads_system_role_keys_only():
    policy = WorkspacePolicy(uuid.uuid4())
    custom, system = uuid.uuid4(), uuid.uuid4()
    policy.add_role(custom, "devops", ["stacks:write"], system=False)
    policy.add_role(system, "viewer", ["stacks:read"], system=True)
    policy.add_member(7, is_owner=False)
    policy.add_binding(7, custom, None, None)
    assert policy.role_keys[7] == set()  # a custom `devops` is not the superuser role
    policy.add_binding(7, system, None, None)
    assert policy.role_keys[7] == {"viewer"} and 7 in policy.vetoed


def test_phase_one_keeps_a_key_whose_name_or_alias_is_custom():
    assert phase_one_keys(["owner", "admin"]) == ["yoda", "darth_vader"]
    assert phase_one_keys(["owner"], {"owner"}) == ["owner"]
    assert phase_one_keys(["owner"], {"yoda"}) == ["owner"]


def _legacy_mode(db, owner, custom_keys=()):
    """Phase 1: an install the bootstrap moved to tenancy, data not rewritten yet."""
    schema_steps.create(db.connection(), checkfirst=True)
    db.execute(schema_steps.insert().values(step="p2_08_members", applied_at=utc_now()))
    db.query(User).filter_by(id=owner.id).update({"role": ["yoda"]})  # as stored then
    for key in custom_keys:  # made by a replica of the previous release
        db.query(Role).filter_by(key=key).delete()
        db.add(Role(key=key, label=key, capabilities=["read"], builtin=False))
    db.commit()


def _new_user(role):
    return {
        "username": "new",
        "fullname": "new",
        "password": "Str0ng!pass-long",
        "email": "new@example.com",
        "squad": ["squad1"],
        "role": role,
    }


def _chief(db):
    return db.query(User).filter_by(username="chief").one()


def test_a_custom_owner_role_is_stored_as_the_custom_one(v2_client, platform, sqlite_db):  # noqa: F811
    _legacy_mode(sqlite_db, _chief(sqlite_db), custom_keys=("owner",))
    url = f"{PREFIX}/platform/users"
    made = v2_client.post(url, json=_new_user(["owner"]), headers=platform["admin"])
    assert made.status_code == 201, made.text
    sqlite_db.expire_all()
    assert sqlite_db.query(User).filter_by(username="new").one().role == ["owner"]


def test_role_writes_wait_while_a_custom_role_holds_a_retired_key(v2_client, platform, sqlite_db):  # noqa: F811
    _legacy_mode(sqlite_db, _chief(sqlite_db), custom_keys=("grogu",))
    url = f"{PREFIX}/platform/users"
    made = v2_client.post(url, json=_new_user(["developer"]), headers=platform["admin"])
    assert made.status_code == 409, made.text


def test_the_repository_stores_the_checked_keys_as_given(sqlite_db):
    from src.users.domain.users import UserCreate
    from src.users.infrastructure import repositories as users

    schema_steps.create(sqlite_db.connection(), checkfirst=True)
    sqlite_db.execute(schema_steps.insert().values(step="p2_08_members", applied_at=utc_now()))
    sqlite_db.commit()  # phase 1: a second translation would store `owner` as the old key
    made = users.create_user(
        sqlite_db,
        UserCreate(username="n", fullname="n", password="x", email="n@x.io", role=["owner"]),
    )
    assert made.role == ["owner"]


def test_a_role_write_holds_the_catalogue_until_it_commits(blank):
    import pytest
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError

    from config.database import Base
    from src.identity.infrastructure.role_rollout import lock_role_catalogue, stored_role_keys

    if blank.dialect.name != "postgresql":
        pytest.skip("advisory locks and FOR UPDATE need Postgres")
    Base.metadata.create_all(blank)
    with blank.begin() as conn:
        conn.execute(Role.__table__.insert().values(key="ops", label="Ops", builtin=False))
    with blank.connect() as writer, blank.connect() as other:
        writer.begin()
        stored_role_keys(writer, ["developer"])  # the handler's one translation
        other.begin()
        other.execute(text("SET lock_timeout = '200ms'"))
        with pytest.raises(OperationalError):  # a catalogue change waits for the write
            lock_role_catalogue(other)
        other.rollback()
        other.begin()
        other.execute(text("SET lock_timeout = '200ms'"))
        with pytest.raises(OperationalError):  # so does a change to a custom row
            other.execute(text("UPDATE roles SET label = 'x' WHERE key = 'ops'"))
        other.rollback()
        writer.rollback()
