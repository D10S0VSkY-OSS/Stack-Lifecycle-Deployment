# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/budgets and finops-summary (cross-tenant cases live in the suite)."""


def test_budget_crud_with_location_conflict_and_204(acme):
    call = acme["call"]
    call("alice", "POST", "/projects", {"name": "Team"})
    created = call("alice", "POST", "/budgets", {"project": "team", "amount": 100})
    assert created.status_code == 201, created.text
    body = created.json()
    assert created.headers["location"].endswith(f"/budgets/{body['id']}")
    assert body["project"] == "team" and body["amount"] == 100
    again = call("alice", "POST", "/budgets", {"project": "team", "amount": 5})
    assert again.status_code == 409
    assert call("alice", "POST", "/budgets", {"project": "team", "amount": -1}).status_code == 422
    changed = call("alice", "PATCH", f"/budgets/{body['id']}", {"amount": 50, "notes": "q4"})
    assert changed.json()["amount"] == 50 and changed.json()["notes"] == "q4"
    assert [b["id"] for b in call("alice", "GET", "/budgets").json()["items"]] == [body["id"]]
    assert call("alice", "DELETE", f"/budgets/{body['id']}").status_code == 204
    assert call("alice", "GET", f"/budgets/{body['id']}").status_code == 404


def test_a_project_reader_sees_only_its_budgets_and_spend(acme):
    call = acme["call"]
    team = call("alice", "POST", "/projects", {"name": "Team"}).json()
    call("alice", "POST", "/projects", {"name": "Other"})
    mine = call("alice", "POST", "/budgets", {"project": "team", "amount": 10}).json()
    other = call("alice", "POST", "/budgets", {"project": "other", "amount": 10}).json()
    acme["grant"]("bob", "finops", project_id=team["id"])
    assert [b["id"] for b in call("bob", "GET", "/budgets").json()["items"]] == [mine["id"]]
    assert call("bob", "GET", f"/budgets/{other['id']}").status_code == 404
    assert call("bob", "DELETE", f"/budgets/{other['id']}").status_code == 404
    summary = call("bob", "GET", "/finops-summary").json()
    assert [r["project"] for r in summary["rows"]] == ["team"]
    assert summary["totals"] == {"budget": 10.0, "deployments": 0, "spend": 0.0, "projects": 1}


def test_a_reader_cannot_write_budgets(acme):
    call = acme["call"]
    team = call("alice", "POST", "/projects", {"name": "Team"}).json()
    budget = call("alice", "POST", "/budgets", {"project": "team"}).json()
    acme["grant"]("bob", "auditor", project_id=team["id"])
    assert call("bob", "GET", f"/budgets/{budget['id']}").status_code == 200
    assert call("bob", "PATCH", f"/budgets/{budget['id']}", {"amount": 1}).status_code == 403
    assert call("bob", "POST", "/budgets", {"project": "team"}).status_code == 403


def test_the_same_project_name_in_two_workspaces_holds_two_budgets(acme, v2_client):
    """Budgets were unique per squad platform-wide: another tenant's name blocked yours."""
    from src.composition.api_v2 import PREFIX

    call = acme["call"]
    call("alice", "POST", "/projects", {"name": "Team"})
    assert call("alice", "POST", "/budgets", {"project": "team"}).status_code == 201
    carol = acme["people"]["carol"][1]
    v2_client.post(f"{PREFIX}/workspaces", json={"name": "Other"}, headers=carol)
    base = f"{PREFIX}/workspaces/other"
    v2_client.post(f"{base}/projects", json={"name": "Team"}, headers=carol)
    created = v2_client.post(f"{base}/budgets", json={"project": "team"}, headers=carol)
    assert created.status_code == 201, created.text


def test_budget_writes_leave_an_activity_line(acme):
    call = acme["call"]
    call("alice", "POST", "/projects", {"name": "Team"})
    created = call("alice", "POST", "/budgets", {"project": "team", "amount": 5}).json()
    call("alice", "PATCH", f"/budgets/{created['id']}", {"amount": 6})
    actions = [a["action"] for a in call("alice", "GET", "/activity").json()["items"]]
    assert actions[:2] == ["Update budget for team", "Set budget 5.0 USD for team"]
