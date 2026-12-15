# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/projects and /environments behaviour."""

import uuid

import pytest

from src.composition.api_v2 import PREFIX
from src.deploy.infrastructure.models import Deploy
from src.tenancy.infrastructure.models import WorkspaceMemberRow


@pytest.fixture
def owner(v2_client, make_user):
    user, headers = make_user("alice")
    ws = v2_client.post(f"{PREFIX}/workspaces", json={"name": "Acme"}, headers=headers).json()
    return {"user": user, "headers": headers, "ws": ws, "base": f"{PREFIX}/workspaces/acme"}


def _post(client, owner, what, body):
    return client.post(f"{owner['base']}/{what}", json=body, headers=owner["headers"])


def test_project_crud_with_location_and_slug_rules(v2_client, owner):
    created = _post(v2_client, owner, "projects", {"name": "Payments API"})
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["slug"] == "payments-api" and body["created_at"].endswith("Z")
    assert created.headers["location"].endswith(f"/workspaces/acme/projects/{body['id']}")
    again = _post(v2_client, owner, "projects", {"name": "x", "slug": "payments-api"})
    assert again.status_code == 409 and again.json()["error"]["code"] == "SLUG_TAKEN"
    by_slug = v2_client.get(f"{owner['base']}/projects/payments-api", headers=owner["headers"])
    assert by_slug.json()["id"] == body["id"]
    patched = v2_client.patch(
        f"{owner['base']}/projects/{body['id']}",
        json={"name": "Payments", "description": "cards"},
        headers=owner["headers"],
    ).json()
    assert (patched["name"], patched["slug"], patched["description"]) == (
        "Payments",
        "payments-api",
        "cards",
    )
    gone = v2_client.delete(f"{owner['base']}/projects/payments-api", headers=owner["headers"])
    assert gone.status_code == 204
    missing = v2_client.get(f"{owner['base']}/projects/payments-api", headers=owner["headers"])
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "NOT_FOUND"


def test_projects_page_by_slug(v2_client, owner):
    for name in ("c", "a", "b"):
        _post(v2_client, owner, "projects", {"name": name})
    first = v2_client.get(f"{owner['base']}/projects?limit=2", headers=owner["headers"]).json()
    assert [p["slug"] for p in first["items"]] == ["a", "b"] and first["next_cursor"]
    rest = v2_client.get(
        f"{owner['base']}/projects",
        params={"limit": 2, "cursor": first["next_cursor"]},
        headers=owner["headers"],
    ).json()
    assert [p["slug"] for p in rest["items"]] == ["c"] and rest["next_cursor"] is None


def test_environments_shared_and_per_project(v2_client, owner):
    project = _post(v2_client, owner, "projects", {"name": "payments"}).json()
    shared = _post(v2_client, owner, "environments", {"name": "dev"})
    assert shared.status_code == 201 and shared.json()["project_id"] is None
    own = _post(v2_client, owner, "environments", {"name": "dev", "project": "payments"})
    assert own.status_code == 201 and own.json()["project_id"] == project["id"]
    clash = _post(v2_client, owner, "environments", {"name": "dev"})
    assert clash.status_code == 409 and clash.json()["error"]["code"] == "SLUG_TAKEN"
    ghost = _post(v2_client, owner, "environments", {"name": "x", "project": "nope"})
    assert ghost.status_code == 404
    pages, cursor = [], None
    while True:
        params = {"limit": 1, **({"cursor": cursor} if cursor else {})}
        page = v2_client.get(
            f"{owner['base']}/environments", params=params, headers=owner["headers"]
        ).json()
        pages += page["items"]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert sorted(e["id"] for e in pages) == sorted([shared.json()["id"], own.json()["id"]])
    in_use = v2_client.delete(f"{owner['base']}/projects/payments", headers=owner["headers"])
    assert in_use.status_code == 409 and in_use.json()["error"]["code"] == "PROJECT_IN_USE"


def test_a_used_environment_cannot_be_deleted(v2_client, owner, sqlite_db):
    env = _post(v2_client, owner, "environments", {"name": "prod"}).json()
    sqlite_db.add(
        Deploy(
            workspace_id=uuid.UUID(owner["ws"]["id"]),
            environment_id=uuid.UUID(env["id"]),
            name="vpc",
            username="alice",
            squad="s1",
        )
    )
    sqlite_db.commit()
    url = f"{owner['base']}/environments/{env['id']}"
    response = v2_client.delete(url, headers=owner["headers"])
    assert response.status_code == 409 and response.json()["error"]["code"] == "ENVIRONMENT_IN_USE"
    assert v2_client.patch(url, json={"protected": True}, headers=owner["headers"]).json()[
        "protected"
    ]


def test_members_without_grants_get_403_and_strangers_404(v2_client, owner, make_user, sqlite_db):
    member, member_h = make_user("amy")
    sqlite_db.add(WorkspaceMemberRow(workspace_id=uuid.UUID(owner["ws"]["id"]), user_id=member.id))
    sqlite_db.commit()
    _, stranger_h = make_user("eve")
    url = f"{owner['base']}/projects"
    assert v2_client.get(url, headers=member_h).status_code == 403
    assert v2_client.post(url, json={"name": "x"}, headers=member_h).status_code == 403
    assert v2_client.get(url, headers=stranger_h).status_code == 404


def test_an_environment_bound_to_a_cloud_account_cannot_be_deleted(v2_client, owner, sqlite_db):
    from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow, CloudAccountRow

    env = _post(v2_client, owner, "environments", {"name": "prod"}).json()
    ws = uuid.UUID(owner["ws"]["id"])
    account = CloudAccountRow(workspace_id=ws, provider="gcp", name="g", mode="key", status="ok")
    sqlite_db.add(account)
    sqlite_db.flush()
    sqlite_db.add(
        CloudAccountBindingRow(
            workspace_id=ws,
            account_id=account.id,
            provider="gcp",
            environment_id=uuid.UUID(env["id"]),
            legacy_id=1,
        )
    )
    sqlite_db.commit()
    response = v2_client.delete(
        f"{owner['base']}/environments/{env['id']}", headers=owner["headers"]
    )
    assert response.status_code == 409 and response.json()["error"]["code"] == "ENVIRONMENT_IN_USE"
