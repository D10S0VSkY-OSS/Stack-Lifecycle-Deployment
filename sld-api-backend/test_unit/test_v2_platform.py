# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/platform: only the platform admin (owner of `default`) gets in.

Every /platform operation, read from the OpenAPI, is called by callers who are not the
platform admin: 403 and nothing written. Then the admin's own flows.
"""

import uuid

import pytest

from src.composition.api_v2 import PREFIX
from src.composition.v1_workspace import default_workspace
from src.tenancy.infrastructure.models import WorkspaceMemberRow, WorkspaceRow
from src.tenancy.infrastructure.v1_scope import SCOPE, bind_workspace
from src.users.infrastructure import repositories as users
from src.users.infrastructure.models import ApiKey, User

PLATFORM = f"{PREFIX}/platform"
STRONG = "Str0ng-and-long-pass!"
BODIES = {
    "create_platform_user": {
        "username": "planted",
        "fullname": "Planted",
        "email": "planted@example.com",
        "password": STRONG,
        "role": ["developer"],
        "squad": ["squad1"],
    },
    "update_platform_user": {"fullname": "taken over"},
    "set_platform_user_password": {"password": STRONG},
    "approve_pending_user": {"role": ["developer"], "squad": ["squad1"]},
    "create_platform_role": {"key": "planted", "label": "Planted"},
    "update_platform_role": {"label": "taken over"},
    "update_platform_settings": {"values": {"SLD_COIN_URL": "http://planted"}},
}


def _member(db, workspace_id, user, is_owner=False):
    db.add(WorkspaceMemberRow(workspace_id=workspace_id, user_id=user.id, is_owner=is_owner))


@pytest.fixture
def platform(sqlite_db, make_user):
    default = default_workspace(sqlite_db)
    other = uuid.uuid4()
    sqlite_db.add(WorkspaceRow(id=other, slug="other", name="Other"))
    root, root_h = make_user("chief", roles=("owner",), squads=("*",))
    dev, dev_h = make_user("dev")
    boss, boss_h = make_user("boss")
    pending, _ = make_user("newbie", roles=("pending",), squads=())
    _member(sqlite_db, default, root, is_owner=True)
    _member(sqlite_db, default, dev)
    _member(sqlite_db, other, boss, is_owner=True)
    sqlite_db.commit()
    bind_workspace(sqlite_db, default)
    _, raw = users.create_api_key(sqlite_db, root.id, "ci")
    sqlite_db.info.pop(SCOPE)
    callers = {
        "member_of_default": dev_h,
        "owner_of_other": boss_h,
        "admin_api_key": {"Authorization": f"Bearer {raw}"},
    }
    ids = {"user_id": str(dev.id), "role_id": "1"}
    return {"admin": root_h, "callers": callers, "ids": ids, "pending": pending, "dev": dev}


def _operations(client):
    paths = client.get(f"{PREFIX}/openapi.json").json()["paths"]
    for path, item in paths.items():
        if path.startswith("/platform"):
            for method, op in item.items():
                yield path, method, op["operationId"]


def _rows(db):
    db.expire_all()
    return [(u.id, u.fullname, u.is_active, u.password, list(u.role)) for u in db.query(User)]


@pytest.mark.parametrize("caller", ["member_of_default", "owner_of_other", "admin_api_key"])
def test_non_admins_get_403_on_every_platform_route(v2_client, platform, sqlite_db, caller):
    before = _rows(sqlite_db)
    found = list(_operations(v2_client))
    assert len(found) >= 15, found
    for path, method, op in found:
        url = PREFIX + path.format(**platform["ids"])
        headers = platform["callers"][caller]
        response = v2_client.request(method.upper(), url, json=BODIES.get(op), headers=headers)
        assert response.status_code == 403, (caller, method, path, response.text)
        assert response.json()["error"]["code"] == "PLATFORM_ADMIN_REQUIRED"
    assert _rows(sqlite_db) == before


def test_anonymous_is_401(v2_client):
    assert v2_client.get(f"{PLATFORM}/users").status_code == 401


def test_admin_lists_users_without_secrets(v2_client, platform):
    page = v2_client.get(f"{PLATFORM}/users?limit=2", headers=platform["admin"]).json()
    assert len(page["items"]) == 2 and page["next_cursor"]
    rest = v2_client.get(
        f"{PLATFORM}/users?cursor={page['next_cursor']}", headers=platform["admin"]
    ).json()
    names = [u["username"] for u in page["items"] + rest["items"]]
    assert names == ["chief", "dev", "boss"]
    assert all("password" not in u and "hash" not in str(u) for u in page["items"])
    pending = v2_client.get(f"{PLATFORM}/pending-users", headers=platform["admin"]).json()
    assert [u["username"] for u in pending["items"]] == ["newbie"]


def test_admin_creates_updates_and_deactivates_a_user(v2_client, platform, sqlite_db):
    admin, body = platform["admin"], BODIES["create_platform_user"]
    created = v2_client.post(f"{PLATFORM}/users", json=body, headers=admin)
    assert created.status_code == 201, created.text
    assert created.headers["location"].endswith(f"/platform/users/{created.json()['id']}")
    again = v2_client.post(f"{PLATFORM}/users", json=body, headers=admin)
    assert again.status_code == 409 and again.json()["error"]["code"] == "USERNAME_TAKEN"
    weak = body | {"username": "weak", "fullname": "Weak", "email": "w@example.com"}
    weak_answer = v2_client.post(
        f"{PLATFORM}/users", json=weak | {"password": "short"}, headers=admin
    )
    assert weak_answer.status_code == 422
    dev_id = platform["ids"]["user_id"]
    renamed = v2_client.patch(
        f"{PLATFORM}/users/{dev_id}", json={"fullname": "Dev Two"}, headers=admin
    )
    assert renamed.json()["fullname"] == "Dev Two" and renamed.json()["role"] == ["developer"]
    gone = v2_client.post(f"{PLATFORM}/users/{dev_id}/deactivation", headers=admin)
    assert gone.status_code == 200 and gone.json()["is_active"] is False
    dev_headers = platform["callers"]["member_of_default"]
    assert v2_client.get(f"{PREFIX}/me", headers=dev_headers).status_code == 401
    assert v2_client.get(f"{PLATFORM}/users/999", headers=admin).status_code == 404


def test_admin_cannot_deactivate_itself(v2_client, platform, sqlite_db):
    me = sqlite_db.query(User).filter_by(username="chief").one()
    answer = v2_client.post(f"{PLATFORM}/users/{me.id}/deactivation", headers=platform["admin"])
    assert answer.status_code == 409 and answer.json()["error"]["code"] == "CANNOT_DEACTIVATE_SELF"


def test_admin_deletes_only_a_deactivated_user(v2_client, platform, sqlite_db):
    admin, dev_id = platform["admin"], platform["ids"]["user_id"]
    url = f"{PLATFORM}/users/{dev_id}"
    active = v2_client.delete(url, headers=admin)
    assert active.status_code == 409 and active.json()["error"]["code"] == "USER_ACTIVE"
    bind_workspace(sqlite_db, default_workspace(sqlite_db))
    users.create_api_key(sqlite_db, int(dev_id), "k")
    sqlite_db.info.pop(SCOPE)
    assert v2_client.post(f"{url}/deactivation", headers=admin).status_code == 200
    assert v2_client.delete(url, headers=admin).status_code == 204
    sqlite_db.expire_all()
    assert sqlite_db.get(User, int(dev_id)) is None
    assert sqlite_db.query(ApiKey).filter_by(user_id=int(dev_id)).count() == 0
    assert v2_client.delete(url, headers=admin).status_code == 404
    me = sqlite_db.query(User).filter_by(username="chief").one()
    own = v2_client.delete(f"{PLATFORM}/users/{me.id}", headers=admin)
    assert own.status_code == 409 and own.json()["error"]["code"] == "CANNOT_DELETE_SELF"


def test_admin_resets_a_password(v2_client, platform, sqlite_db):
    dev_id = platform["ids"]["user_id"]
    url = f"{PLATFORM}/users/{dev_id}/password"
    assert (
        v2_client.put(url, json={"password": STRONG}, headers=platform["admin"]).status_code == 204
    )
    sqlite_db.expire_all()
    assert sqlite_db.get(User, int(dev_id)).password != "x"
    assert (
        v2_client.put(url, json={"password": "weak"}, headers=platform["admin"]).status_code == 422
    )


def test_pending_users_are_approved_or_rejected(v2_client, platform, sqlite_db, make_user):
    admin, newbie = platform["admin"], platform["pending"]
    approval = {"role": ["developer"], "squad": ["squad1"]}
    url = f"{PLATFORM}/pending-users/{newbie.id}"
    approved = v2_client.post(f"{url}/approval", json=approval, headers=admin)
    assert approved.status_code == 200 and approved.json()["pending"] is False
    assert v2_client.post(f"{url}/approval", json=approval, headers=admin).status_code == 404
    other, _ = make_user("other", roles=("pending",), squads=())
    still = v2_client.post(
        f"{PLATFORM}/pending-users/{other.id}/approval",
        json={"role": ["pending"], "squad": ["s"]},
        headers=admin,
    )
    assert still.status_code == 422
    assert (
        v2_client.delete(f"{PLATFORM}/pending-users/{other.id}", headers=admin).status_code == 204
    )
    assert sqlite_db.query(User).filter_by(username="other").count() == 0
    dev_id = platform["ids"]["user_id"]
    assert v2_client.delete(f"{PLATFORM}/pending-users/{dev_id}", headers=admin).status_code == 404


def _bound(db, user, roles, squads):
    """A default member whose bindings come from its v1 roles, as v1's sync writes them."""
    from src.identity.infrastructure.legacy_access import sync_member, vocabulary

    workspace_id = default_workspace(db)
    _member(db, workspace_id, user)
    db.flush()
    conn = db.connection()
    sync_member(conn, workspace_id, user.id, roles, squads, vocabulary(conn))
    db.commit()


def test_a_v1_master_in_default_is_a_platform_admin(v2_client, platform, sqlite_db, make_user):
    from src.roles.infrastructure.models import Role

    sqlite_db.add(Role(key="platform_boss", label="Boss", capabilities=["admin"], builtin=False))
    sqlite_db.commit()
    boss, boss_h = make_user("pboss", roles=("platform_boss",), squads=("*",))
    _bound(sqlite_db, boss, ["platform_boss"], ["*"])
    assert v2_client.get(f"{PLATFORM}/users", headers=boss_h).status_code == 200


def test_a_squad_admin_is_not_a_platform_admin(v2_client, platform, sqlite_db, make_user):
    squad_admin, headers = make_user("sqadmin", roles=("admin",), squads=("squad1",))
    _bound(sqlite_db, squad_admin, ["admin"], ["squad1"])
    answer = v2_client.get(f"{PLATFORM}/users", headers=headers)
    assert answer.status_code == 403, answer.text
