# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2 roles, members, bindings, invitations and API keys, with the escalation rules."""


def _code(response):
    return response.status_code, response.json()["error"]["code"]


def test_system_roles_are_seeded_and_read_only(acme):
    roles = acme["call"]("alice", "GET", "/roles").json()["items"]
    assert {r["key"] for r in roles} == {
        "auditor",
        "developer",
        "devops",
        "finops",
        "service",
        "viewer",
    }
    auditor = next(r for r in roles if r["key"] == "auditor")
    assert all(p.endswith(":read") for p in auditor["permissions"])
    changed = acme["call"]("alice", "PATCH", "/roles/auditor", {"permissions": ["stacks:write"]})
    assert _code(changed) == (403, "SYSTEM_ROLE_IMMUTABLE")
    assert _code(acme["call"]("alice", "DELETE", "/roles/devops")) == (403, "SYSTEM_ROLE_IMMUTABLE")
    catalogue = acme["call"]("alice", "GET", "/permissions").json()["items"]
    assert "deployments:apply" in catalogue and "*" not in catalogue


def test_custom_role_crud_and_its_rules(acme):
    call = acme["call"]
    made = call(
        "alice", "POST", "/roles", {"key": "ops", "name": "Ops", "permissions": ["stacks:read"]}
    )
    assert made.status_code == 201 and made.headers["location"].endswith(made.json()["id"])
    assert _code(call("alice", "POST", "/roles", {"key": "ops", "name": "x"})) == (
        409,
        "ROLE_KEY_TAKEN",
    )
    star = call("alice", "POST", "/roles", {"key": "all", "name": "x", "permissions": ["*"]})
    assert _code(star) == (422, "FULL_ACCESS_NOT_ASSIGNABLE")
    bogus = call("alice", "POST", "/roles", {"key": "bad", "name": "x", "permissions": ["x:y"]})
    assert _code(bogus) == (422, "INVALID_PERMISSION")
    assert call("alice", "POST", "/roles", {"key": "v1-x", "name": "x"}).status_code == 422
    acme["grant"]("bob", "ops")
    assert _code(call("alice", "DELETE", "/roles/ops")) == (409, "ROLE_IN_USE")
    patched = call("alice", "PATCH", "/roles/ops", {"permissions": ["stacks:read", "stacks:write"]})
    assert patched.json()["permissions"] == ["stacks:read", "stacks:write"]


def test_nobody_grants_what_they_lack(acme):
    """devops holds members:write but not workspace:manage, approvals or the owner flag."""
    call = acme["call"]
    acme["grant"]("bob", "devops")
    wider = call(
        "bob", "POST", "/roles", {"key": "boss", "name": "x", "permissions": ["workspace:manage"]}
    )
    assert _code(wider) == (403, "PRIVILEGE_ESCALATION")
    fine = call(
        "bob", "POST", "/roles", {"key": "reader", "name": "x", "permissions": ["stacks:read"]}
    )
    assert fine.status_code == 201
    carol = acme["member_id"]("carol")
    owner = call("bob", "PATCH", f"/members/{carol}", {"is_owner": True})
    assert _code(owner) == (403, "PRIVILEGE_ESCALATION")
    custom = call(
        "alice",
        "POST",
        "/roles",
        {"key": "approver", "name": "x", "permissions": ["deployments:approve"]},
    )
    assert custom.status_code == 201
    granted = call("bob", "POST", f"/members/{carol}/bindings", {"role": "approver"})
    assert _code(granted) == (403, "PRIVILEGE_ESCALATION")
    assert (
        call("bob", "POST", f"/members/{carol}/bindings", {"role": "developer"}).status_code == 201
    )


def test_a_project_scoped_grant_cannot_grant_wider(acme, v2_client):
    call = acme["call"]
    project = call("alice", "POST", "/projects", {"name": "payments"}).json()["id"]
    acme["grant"]("bob", "devops", project_id=project)
    carol = acme["member_id"]("carol")
    wide = call("bob", "POST", f"/members/{carol}/bindings", {"role": "developer"})
    assert _code(wide) == (403, "PERMISSION_DENIED")  # members:write is project-scoped only


def test_the_last_owner_stays(acme):
    call = acme["call"]
    alice = acme["member_id"]("alice")
    assert _code(call("alice", "PATCH", f"/members/{alice}", {"is_owner": False})) == (
        409,
        "LAST_OWNER",
    )
    assert _code(call("alice", "DELETE", f"/members/{alice}")) == (409, "LAST_OWNER")
    bob = acme["member_id"]("bob")
    assert call("alice", "PATCH", f"/members/{bob}", {"is_owner": True}).json()["is_owner"]
    assert call("alice", "PATCH", f"/members/{alice}", {"is_owner": False}).status_code == 200


def test_auditor_reads_and_never_writes(acme):
    acme["grant"]("bob", "auditor")
    assert acme["call"]("bob", "GET", "/projects").status_code == 200
    denied = acme["call"]("bob", "POST", "/projects", {"name": "x"})
    assert _code(denied) == (403, "PERMISSION_DENIED")


def test_unbinding_takes_effect_at_once(acme):
    member = acme["grant"]("bob", "developer")
    assert acme["call"]("bob", "GET", "/projects").status_code == 200
    binding = member["bindings"][0]["id"]
    gone = acme["call"]("alice", "DELETE", f"/members/{member['id']}/bindings/{binding}")
    assert gone.status_code == 204
    assert acme["call"]("bob", "GET", "/projects").status_code == 403


def test_project_scoped_members_see_their_projects_only(acme):
    call = acme["call"]
    pay = call("alice", "POST", "/projects", {"name": "payments"}).json()["id"]
    bill = call("alice", "POST", "/projects", {"name": "billing"}).json()["id"]
    shared = call("alice", "POST", "/environments", {"name": "prod"}).json()["id"]
    own = call("alice", "POST", "/environments", {"name": "sandbox", "project": bill}).json()["id"]
    acme["grant"]("bob", "developer", project_id=pay)
    listed = call("bob", "GET", "/projects").json()["items"]
    assert [p["id"] for p in listed] == [pay]
    assert call("bob", "GET", f"/projects/{bill}").status_code == 404
    assert call("bob", "GET", f"/projects/{pay}").status_code == 200
    envs = [e["id"] for e in call("bob", "GET", "/environments").json()["items"]]
    assert envs == [shared]
    assert call("bob", "GET", f"/environments/{own}").status_code == 404
    assert _code(call("bob", "PATCH", f"/projects/{pay}", {"name": "x"})) == (
        403,
        "PERMISSION_DENIED",
    )
    assert call("carol", "GET", "/projects").status_code == 403  # no binding at all


def test_removing_a_member_takes_the_power_to_unbind_its_roles(acme):
    call = acme["call"]
    approver = {"key": "approver", "name": "x", "permissions": ["deployments:approve"]}
    assert call("alice", "POST", "/roles", approver).status_code == 201
    acme["grant"]("bob", "devops")
    acme["grant"]("carol", "approver")
    carol = acme["member_id"]("carol")
    assert _code(call("bob", "DELETE", f"/members/{carol}")) == (403, "PRIVILEGE_ESCALATION")
    assert call("alice", "DELETE", f"/members/{carol}").status_code == 204


def test_a_role_once_accepted_can_still_be_deleted(acme, v2_client, make_user):
    from src.composition.api_v2 import PREFIX

    call = acme["call"]
    assert call("alice", "POST", "/roles", {"key": "temp", "name": "x"}).status_code == 201
    invited = call("alice", "POST", "/invitations", {"email": "dora@example.com", "role": "temp"})
    assert _code(call("alice", "DELETE", "/roles/temp")) == (409, "ROLE_IN_USE")  # pending
    _, dora_h = make_user("dora")
    token = invited.json()["token"]
    assert v2_client.post(f"{PREFIX}/invitations/{token}/accept", headers=dora_h).status_code == 200
    member = call("alice", "GET", f"/members/{acme['member_id']('dora')}").json()
    binding = member["bindings"][0]["id"]
    assert call("alice", "DELETE", f"/members/{member['id']}/bindings/{binding}").status_code == 204
    assert call("alice", "DELETE", "/roles/temp").status_code == 204  # accepted: not in use


def test_v1_master_is_never_assignable_through_v2(acme, sqlite_db):
    import uuid

    from src.identity.infrastructure.role_rows import ensure_v1_master

    workspace_id = uuid.UUID(acme["call"]("alice", "GET", "").json()["id"])
    ensure_v1_master(sqlite_db.connection(), workspace_id)
    sqlite_db.commit()
    call, bob = acme["call"], acme["member_id"]("bob")
    bound = call("alice", "POST", f"/members/{bob}/bindings", {"role": "v1.master"})
    assert _code(bound) == (422, "ROLE_NOT_ASSIGNABLE")
    invited = call("alice", "POST", "/invitations", {"email": "z@e.com", "role": "v1.master"})
    assert _code(invited) == (422, "ROLE_NOT_ASSIGNABLE")
    keyed = call("alice", "POST", "/api-keys", {"name": "k", "role": "v1.master"})
    assert _code(keyed) == (422, "ROLE_NOT_ASSIGNABLE")
