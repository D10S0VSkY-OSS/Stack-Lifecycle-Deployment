# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/schedules behaviour (cross-tenant cases live in the suite)."""

import uuid

import pytest

from src.policies.infrastructure.models import Policy
from src.tenancy.infrastructure.models import WorkspaceRow


@pytest.fixture
def governance(acme, sqlite_db):
    workspace = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    policy = Policy(workspace_id=workspace.id, name="tags", template_key="t", squad="acme")
    sqlite_db.add(policy)
    sqlite_db.commit()
    return {"action": "custodian", "cron": "0 3 * * *", "policy_id": policy.id}


def test_schedule_crud_with_location_owner_and_204(acme, governance):
    call = acme["call"]
    created = call("alice", "POST", "/schedules", governance)
    assert created.status_code == 201, created.text
    body = created.json()
    assert created.headers["location"].endswith(f"/schedules/{body['id']}")
    assert body["owner_id"] == str(acme["people"]["alice"][0].id)
    assert body["next_run_at"].endswith("Z") and body["target_kind"] == "policy"
    listed = call("alice", "GET", "/schedules").json()
    assert "items" in listed, listed
    assert [s["id"] for s in listed["items"]] == [body["id"]] and listed["next_cursor"] is None
    paused = call("alice", "PATCH", f"/schedules/{body['id']}", {"enabled": False})
    assert paused.json()["enabled"] is False
    assert call("alice", "GET", f"/schedules/{body['id']}/runs").json()["items"] == []
    assert call("alice", "DELETE", f"/schedules/{body['id']}").status_code == 204
    assert call("alice", "GET", f"/schedules/{body['id']}").status_code == 404


def test_nobody_schedules_an_action_they_could_not_run(acme, governance):
    acme["grant"]("bob", "developer")  # schedules:write, but no governance:run
    refused = acme["call"]("bob", "POST", "/schedules", governance)
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "PERMISSION_DENIED"


def test_a_too_frequent_or_broken_cron_is_422(acme, governance):
    for cron in ("*/5 * * * *", "61 * * * * *"):
        refused = acme["call"]("alice", "POST", "/schedules", governance | {"cron": cron})
        assert refused.status_code == 422, refused.text


def test_an_action_needs_its_own_kind_of_target(acme, governance):
    body = {"action": "apply", "cron": "0 3 * * *", "policy_id": governance["policy_id"]}
    assert acme["call"]("alice", "POST", "/schedules", body).status_code == 422


def test_whoever_changes_when_it_runs_becomes_its_owner(acme, governance, sqlite_db):
    created = acme["call"]("alice", "POST", "/schedules", governance).json()
    acme["grant"]("carol", "devops")  # governance:run and schedules:write
    changed = acme["call"]("carol", "PATCH", f"/schedules/{created['id']}", {"cron": "0 4 * * *"})
    assert changed.status_code == 200, changed.text
    assert changed.json()["owner_id"] == str(acme["people"]["carol"][0].id)


def test_an_unknown_target_is_404(acme):
    body = {"action": "custodian", "cron": "0 3 * * *", "policy_id": 99999}
    assert acme["call"]("alice", "POST", "/schedules", body).status_code == 404
    assert acme["call"]("alice", "GET", f"/schedules/{uuid.uuid4()}").status_code == 404
