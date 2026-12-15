# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/me and /api/v2/workspaces behaviour."""

from src.composition.api_v2 import PREFIX
from src.tenancy.infrastructure.models import WorkspaceMemberRow, WorkspaceRow


def _create(client, headers, name, **extra):
    return client.post(f"{PREFIX}/workspaces", json={"name": name, **extra}, headers=headers)


def test_me_answers_the_caller(v2_client, make_user):
    user, headers = make_user("alice")
    body = v2_client.get(f"{PREFIX}/me", headers=headers).json()
    assert body == {
        "id": str(user.id),
        "username": "alice",
        "fullname": "alice",
        "email": "alice@example.com",
        "locale": None,
        "effective_locale": "es",
    }


def test_creator_becomes_owner_and_location_points_at_it(v2_client, make_user):
    _, headers = make_user("alice")
    response = _create(v2_client, headers, "Acme Platform")
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["slug"] == "acme-platform" and body["is_owner"] and body["status"] == "active"
    assert body["created_at"].endswith("Z")
    assert response.headers["location"].endswith(f"{PREFIX}/workspaces/{body['id']}")
    by_slug = v2_client.get(f"{PREFIX}/workspaces/acme-platform", headers=headers)
    assert by_slug.json()["id"] == body["id"]


def test_slug_rules(v2_client, make_user):
    _, headers = make_user("alice")
    assert _create(v2_client, headers, "One", slug="taken").status_code == 201
    again = _create(v2_client, headers, "Two", slug="taken")
    assert again.status_code == 409 and again.json()["error"]["code"] == "SLUG_TAKEN"
    reserved = _create(v2_client, headers, "Default")  # v1's tenant, even before it exists
    assert reserved.status_code == 409 and reserved.json()["error"]["code"] == "SLUG_TAKEN"
    bad = _create(v2_client, headers, "Bad", slug="Not_Valid")
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "INVALID_SLUG"
    assert _create(v2_client, headers, "!!!").status_code == 422
    uuid_like = _create(v2_client, headers, "Id", slug="0" * 32)
    assert uuid_like.status_code == 422 and uuid_like.json()["error"]["code"] == "INVALID_SLUG"


def test_list_shows_only_my_workspaces_with_keyset_pages(v2_client, make_user):
    _, alice = make_user("alice")
    _, bob = make_user("bob")
    for slug in ("a1", "a2", "a3"):
        _create(v2_client, alice, slug)
    _create(v2_client, bob, "b1")
    first = v2_client.get(f"{PREFIX}/workspaces?limit=2", headers=alice).json()
    assert [w["slug"] for w in first["items"]] == ["a1", "a2"] and first["next_cursor"]
    rest = v2_client.get(
        f"{PREFIX}/workspaces", params={"limit": 2, "cursor": first["next_cursor"]}, headers=alice
    ).json()
    assert [w["slug"] for w in rest["items"]] == ["a3"] and rest["next_cursor"] is None


def test_only_the_owner_renames(v2_client, make_user, sqlite_db):
    _, owner = make_user("alice")
    member, member_headers = make_user("amy")
    ws = _create(v2_client, owner, "Acme").json()
    sqlite_db.add(WorkspaceMemberRow(workspace_id=_uuid(ws["id"]), user_id=member.id))
    sqlite_db.commit()
    url = f"{PREFIX}/workspaces/{ws['id']}"
    assert v2_client.get(url, headers=member_headers).json()["is_owner"] is False
    denied = v2_client.patch(url, json={"name": "Mine"}, headers=member_headers)
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "PERMISSION_DENIED"
    renamed = v2_client.patch(url, json={"name": "Acme Two"}, headers=owner)
    assert renamed.status_code == 200 and renamed.json()["name"] == "Acme Two"


def test_suspended_workspace_is_hidden_even_from_its_owner(v2_client, make_user, sqlite_db):
    _, owner = make_user("alice")
    ws = _create(v2_client, owner, "Acme").json()
    sqlite_db.get(WorkspaceRow, _uuid(ws["id"])).status = "suspended"
    sqlite_db.commit()
    assert v2_client.get(f"{PREFIX}/workspaces/{ws['id']}", headers=owner).status_code == 404
    listed = v2_client.get(f"{PREFIX}/workspaces", headers=owner).json()["items"]
    assert ws["id"] not in [w["id"] for w in listed]


def test_validation_errors_do_not_echo_the_input(v2_client, make_user):
    _, headers = make_user("alice")
    response = _create(v2_client, headers, "x", secret="hunter2")
    assert response.status_code == 422
    assert "hunter2" not in response.text


def _uuid(value):
    import uuid

    return uuid.UUID(value)


def test_an_approved_user_without_a_workspace_joins_default(v2_client, make_user):
    _, headers = make_user("newcomer")
    listed = v2_client.get(f"{PREFIX}/workspaces", headers=headers).json()["items"]
    assert [w["slug"] for w in listed] == ["default"]


def test_a_pending_user_joins_nothing(v2_client, make_user):
    _, headers = make_user("waiting", roles=("pending",))
    assert v2_client.get(f"{PREFIX}/workspaces", headers=headers).json()["items"] == []
