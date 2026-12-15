# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A v1 master is a platform admin, never an owner: through /api/v2/platform it cannot
raise itself, hand out owner, or take over an owner's account (here or of another
workspace). Owners keep those powers over everyone else."""

import pytest

from src.roles.infrastructure.models import Role
from src.users.infrastructure.models import User
from test_unit.test_v2_platform import PLATFORM, STRONG, _bound, platform  # noqa: F401

pytestmark = pytest.mark.usefixtures("platform")


@pytest.fixture
def master(sqlite_db, make_user):
    sqlite_db.add(Role(key="platform_boss", label="Boss", capabilities=["admin"], builtin=False))
    sqlite_db.commit()
    user, headers = make_user("pboss", roles=("platform_boss",), squads=("*",))
    _bound(sqlite_db, user, ["platform_boss"], ["*"])
    return user, headers


def _id(db, name):
    return db.query(User).filter_by(username=name).one().id


def test_a_master_cannot_hand_out_or_take_owner(v2_client, master, sqlite_db):
    me, headers = master
    new = {
        "username": "x",
        "fullname": "x",
        "email": "x@example.com",
        "password": STRONG,
        "role": ["owner"],
        "squad": ["*"],
    }
    assert v2_client.post(f"{PLATFORM}/users", json=new, headers=headers).status_code == 403
    raise_me = v2_client.patch(
        f"{PLATFORM}/users/{me.id}", json={"role": ["owner"]}, headers=headers
    )
    assert raise_me.status_code == 403
    sqlite_db.expire_all()
    assert sqlite_db.get(User, me.id).role == ["platform_boss"]


@pytest.mark.parametrize("target", ["chief", "boss"])  # owner of default, owner of other
def test_a_master_cannot_take_over_an_owner_account(v2_client, master, sqlite_db, target):
    _, headers = master
    owner = _id(sqlite_db, target)
    url = f"{PLATFORM}/users/{owner}"
    for change in ({"email": "me@evil.io"}, {"role": ["developer"]}, {"fullname": "Mine"}):
        assert v2_client.patch(url, json=change, headers=headers).status_code == 403, change
    password = v2_client.put(f"{url}/password", json={"password": STRONG}, headers=headers)
    assert password.status_code == 403
    assert v2_client.post(f"{url}/deactivation", headers=headers).status_code == 403
    sqlite_db.expire_all()
    row = sqlite_db.get(User, owner)
    assert row.is_active and row.password == "x" and "evil" not in row.email


def test_the_owner_of_default_cannot_reach_another_workspaces_owner(
    v2_client,
    platform,  # noqa: F811
    sqlite_db,
):
    admin, boss = platform["admin"], _id(sqlite_db, "boss")
    url = f"{PLATFORM}/users/{boss}"
    assert (
        v2_client.put(f"{url}/password", json={"password": STRONG}, headers=admin).status_code
        == 403
    )
    assert v2_client.patch(url, json={"email": "me@evil.io"}, headers=admin).status_code == 403
    assert v2_client.post(f"{url}/deactivation", headers=admin).status_code == 403
    dev = platform["ids"]["user_id"]  # a plain member stays the admin's to edit
    edited = v2_client.patch(f"{PLATFORM}/users/{dev}", json={"fullname": "Dev"}, headers=admin)
    assert edited.status_code == 200


def test_a_master_cannot_widen_a_role_to_admin(v2_client, master, sqlite_db):
    _, headers = master
    sqlite_db.add(Role(key="reader_x", label="R", capabilities=["read"], builtin=False))
    sqlite_db.commit()
    role_id = sqlite_db.query(Role).filter_by(key="reader_x").one().id
    widened = v2_client.patch(
        f"{PLATFORM}/roles/{role_id}", json={"capabilities": ["admin"]}, headers=headers
    )
    assert widened.status_code == 403
