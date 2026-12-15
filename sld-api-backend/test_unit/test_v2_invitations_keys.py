# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Invitations (hashed token, single use, expiry, revoke) and workspace API keys
(shown once, hashed, capped to a role, revoked or rotated -> 401)."""

from datetime import timedelta

from src.composition.api_v2 import PREFIX
from src.tenancy.infrastructure.invitation_models import InvitationRow
from src.users.infrastructure.models import ApiKey
from test_unit.test_v2_access import _code


def _invite(acme, email="dora@example.com", **extra):
    return acme["call"](
        "alice", "POST", "/invitations", {"email": email, "role": "developer", **extra}
    )


def _accept(client, token, headers):
    return client.post(f"{PREFIX}/invitations/{token}/accept", headers=headers)


def test_only_the_invitee_previews_and_previewing_joins_nobody(acme, v2_client, make_user):
    token = _invite(acme).json()["token"]
    _, eve_h = make_user("eve")
    assert v2_client.get(f"{PREFIX}/invitations/{token}", headers=eve_h).status_code == 404
    _, dora_h = make_user("dora")
    seen = v2_client.get(f"{PREFIX}/invitations/{token}", headers=dora_h)
    assert seen.status_code == 200, seen.text
    body = seen.json()
    assert body["inviter"] == "alice" and body["role"] == "Developer"
    assert set(body) == {"workspace_name", "inviter", "role", "expires_at"}
    assert acme["call"]("dora", "GET", "/projects", headers=dora_h).status_code == 404
    assert _accept(v2_client, token, dora_h).status_code == 200  # still usable


def test_an_invitation_is_hashed_single_use_and_for_its_email(
    acme, v2_client, make_user, sqlite_db
):
    made = _invite(acme, email="Dora@Example.com")
    assert made.status_code == 201, made.text
    token = made.json()["token"]
    stored = sqlite_db.query(InvitationRow).one()
    assert stored.email == "dora@example.com" and token not in stored.token_hash
    listed = acme["call"]("alice", "GET", "/invitations").json()["items"]
    assert listed[0]["status"] == "pending" and "token" not in listed[0]
    assert _code(_invite(acme)) == (409, "INVITATION_PENDING")
    _, eve_h = make_user("eve")
    assert _accept(v2_client, token, eve_h).status_code == 404  # another email
    dora, dora_h = make_user("dora")
    joined = _accept(v2_client, token, dora_h)
    assert joined.status_code == 200 and joined.json()["workspace_slug"] == "acme"
    assert acme["call"]("dora", "GET", "/projects", headers=dora_h).status_code == 200
    assert _accept(v2_client, token, dora_h).status_code == 404  # single use
    assert _code(_invite(acme)) == (409, "ALREADY_MEMBER")


def test_expired_and_revoked_invitations_do_not_work(acme, v2_client, make_user, sqlite_db):
    token = _invite(acme).json()["token"]
    row = sqlite_db.query(InvitationRow).one()
    row.expires_at -= timedelta(days=8)
    sqlite_db.commit()
    _, dora_h = make_user("dora")
    assert _code(_accept(v2_client, token, dora_h)) == (409, "INVITATION_EXPIRED")
    again = _invite(acme)  # an expired one no longer blocks
    assert again.status_code == 201
    invitation = again.json()["invitation"]["id"]
    assert acme["call"]("alice", "DELETE", f"/invitations/{invitation}").status_code == 204
    assert _accept(v2_client, again.json()["token"], dora_h).status_code == 404


def test_inviting_obeys_the_escalation_rules(acme):
    acme["grant"]("bob", "developer")
    assert _code(
        acme["call"]("bob", "POST", "/invitations", {"email": "x@example.com", "role": "developer"})
    ) == (
        403,
        "PERMISSION_DENIED",
    )
    acme["grant"]("bob", "devops")
    alice_only = acme["call"](
        "alice",
        "POST",
        "/roles",
        {"key": "approver", "name": "x", "permissions": ["deployments:approve"]},
    )
    assert alice_only.status_code == 201
    wider = acme["call"](
        "bob", "POST", "/invitations", {"email": "x@example.com", "role": "approver"}
    )
    assert _code(wider) == (403, "PRIVILEGE_ESCALATION")


def test_a_key_is_shown_once_capped_to_its_role_and_dies_when_revoked(acme, v2_client, sqlite_db):
    call = acme["call"]
    made = call("alice", "POST", "/api-keys", {"name": "ci", "role": "auditor"})
    assert made.status_code == 201, made.text
    secret, key_id = made.json()["secret"], made.json()["key"]["id"]
    assert made.headers["location"].endswith(f"/api-keys/{key_id}")
    stored = sqlite_db.query(ApiKey).filter_by(id=int(key_id)).one()
    assert stored.key_hash != secret and secret not in str(call("alice", "GET", "/api-keys").json())
    as_key = {"Authorization": f"Bearer {secret}"}
    assert call("alice", "GET", "/projects", headers=as_key).status_code == 200
    capped = call("alice", "POST", "/projects", {"name": "x"}, headers=as_key)
    assert _code(capped) == (403, "PERMISSION_DENIED")  # alice owns; her auditor key reads
    assert call("alice", "POST", "/api-keys", {"name": "y"}, headers=as_key).status_code == 403
    assert call("alice", "DELETE", f"/api-keys/{key_id}").status_code == 204
    assert call("alice", "GET", "/projects", headers=as_key).status_code == 401


def test_rotation_replaces_the_secret_and_only_for_its_user(acme):
    call = acme["call"]
    acme["grant"]("bob", "devops")
    made = call("bob", "POST", "/api-keys", {"name": "bob-ci"}).json()
    key_id, old = made["key"]["id"], made["secret"]
    assert _code(call("alice", "POST", f"/api-keys/{key_id}/rotations")) == (403, "NOT_YOUR_KEY")
    rotated = call("bob", "POST", f"/api-keys/{key_id}/rotations")
    assert rotated.status_code == 201 and rotated.json()["secret"] != old
    assert (
        call("bob", "GET", "/projects", headers={"Authorization": f"Bearer {old}"}).status_code
        == 401
    )
    new = {"Authorization": f"Bearer {rotated.json()['secret']}"}
    assert call("bob", "GET", "/projects", headers=new).status_code == 200


def test_a_key_role_wider_than_its_maker_is_refused(acme):
    acme["grant"]("bob", "developer")
    assert _code(acme["call"]("bob", "POST", "/api-keys", {"name": "x"})) == (
        403,
        "PERMISSION_DENIED",
    )
    custom = acme["call"](
        "alice", "POST", "/roles", {"key": "keys", "name": "x", "permissions": ["api-keys:write"]}
    )
    assert custom.status_code == 201
    acme["grant"]("bob", "keys")
    wider = acme["call"]("bob", "POST", "/api-keys", {"name": "x", "role": "devops"})
    assert _code(wider) == (403, "PRIVILEGE_ESCALATION")
