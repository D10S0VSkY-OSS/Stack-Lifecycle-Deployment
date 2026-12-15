# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The assistant in /api/v2: members of the workspace only, bound to it."""

from src.composition.api_v2 import PREFIX


def test_a_member_reads_their_conversations_and_notices(acme):
    call = acme["call"]
    assert call("alice", "GET", "/assistant/conversations").json() == []
    assert call("bob", "GET", "/assistant/notices/unread").status_code == 200


def test_a_stranger_does_not_see_the_workspace(acme, v2_client, make_user):
    _, headers = make_user("mallory")
    url = f"{PREFIX}/workspaces/acme/assistant/conversations"
    assert v2_client.get(url, headers=headers).status_code == 404


def test_anonymous_calls_are_refused(v2_client):
    assert v2_client.get(f"{PREFIX}/workspaces/acme/assistant/look").status_code == 401


def test_writes_land_in_the_workspace_of_the_path(acme, sqlite_db):
    from src.assistant.infrastructure.models import ConversationRow
    from src.tenancy.infrastructure.models import WorkspaceRow

    body = {"title": "hi", "messages": [{"id": "m1", "role": "user", "content": "hi"}]}
    saved = acme["call"]("alice", "PUT", "/assistant/conversations/c1", body)
    assert saved.status_code == 200, saved.text
    acme_id = sqlite_db.query(WorkspaceRow.id).filter_by(slug="acme").scalar()
    row = sqlite_db.query(ConversationRow).filter_by(id="c1").one()
    assert row.workspace_id == acme_id


def test_a_role_capped_key_is_refused(acme):
    call = acme["call"]
    secret = call("alice", "POST", "/api-keys", {"name": "ci", "role": "auditor"}).json()["secret"]
    as_key = {"Authorization": f"Bearer {secret}"}
    assert call("alice", "GET", "/assistant/look", headers=as_key).status_code == 403
    run = {"threadId": "t", "runId": "r", "messages": []}
    assert call("alice", "POST", "/assistant/agui", run, headers=as_key).status_code == 403
