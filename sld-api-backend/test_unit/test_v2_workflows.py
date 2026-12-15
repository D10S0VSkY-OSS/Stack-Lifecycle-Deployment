# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/workflows and /workflow-runs (cross-tenant cases in the suite)."""

import pytest

from src.stacks.infrastructure.models import Stack
from src.tenancy.infrastructure.models import WorkspaceRow
from src.workflows.application import runs_v2


@pytest.fixture
def engine(acme, sqlite_db, monkeypatch):
    """A stack to deploy, projects team and other, and the engine replaced by a log."""
    moved = []

    async def advance_run(db, run_id):
        moved.append(run_id)

    monkeypatch.setattr(runs_v2, "advance_run", advance_run)
    workspace = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    sqlite_db.add(Stack(workspace_id=workspace.id, stack_name="vpc", var_json={}))
    sqlite_db.commit()
    team = acme["call"]("alice", "POST", "/projects", {"name": "Team"}).json()
    acme["call"]("alice", "POST", "/projects", {"name": "Other"})
    return {"moved": moved, "team": team}


def _flow(name="net", project="team", **step):
    node = {"stack_name": "vpc", "environment": "dev", **step}
    gate = {"kind": "approval", "needs": ["net"], "approvers": ["carol"]}
    return {
        "name": name,
        "project": project,
        "definition": {"environments": {"net": node, "gate": gate}},
    }


def test_workflow_crud_and_a_run(acme, engine):
    call = acme["call"]
    created = call("alice", "POST", "/workflows", _flow())
    assert created.status_code == 201, created.text
    flow = created.json()
    assert created.headers["location"].endswith(f"/workflows/{flow['id']}")
    assert call("alice", "POST", "/workflows", _flow()).status_code == 409
    renamed = call("alice", "PUT", f"/workflows/{flow['id']}", _flow(name="net2"))
    assert renamed.json()["name"] == "net2"
    run = call("alice", "POST", f"/workflows/{flow['id']}/runs", {"action": "plan"})
    assert run.status_code == 201, run.text
    body = run.json()
    assert run.headers["location"].endswith(f"/workflow-runs/{body['id']}")
    assert {n["key"] for n in body["nodes"]} == {"net", "gate"}
    assert engine["moved"] == [int(body["id"])]
    listed = call("alice", "GET", f"/workflow-runs?workflow_id={flow['id']}").json()["items"]
    assert [r["id"] for r in listed] == [body["id"]]
    cancelled = call("alice", "POST", f"/workflow-runs/{body['id']}/cancellation")
    assert cancelled.json()["status"] == "CANCELLED"
    assert call("alice", "DELETE", f"/workflows/{flow['id']}").status_code == 204


def test_a_step_in_another_project_needs_rights_there(acme, engine):
    call = acme["call"]
    acme["grant"]("bob", "developer", project_id=engine["team"]["id"])
    mine = call("bob", "POST", "/workflows", _flow())
    assert mine.status_code == 201, mine.text
    foreign = call("bob", "POST", "/workflows", _flow(name="x", squad="other"))
    assert foreign.status_code == 422
    planted = call("alice", "POST", "/workflows", _flow(name="y", squad="other")).json()
    assert call("bob", "GET", f"/workflows/{planted['id']}").status_code == 200
    refused = call("bob", "POST", f"/workflows/{planted['id']}/runs", {"action": "apply"})
    assert refused.status_code == 403 and engine["moved"] == []
    ran = call("bob", "POST", f"/workflows/{mine.json()['id']}/runs", {"action": "apply"})
    assert ran.status_code == 201


def test_only_a_named_approver_or_a_project_approver_decides(acme, engine):
    call = acme["call"]
    flow = call("alice", "POST", "/workflows", _flow()).json()
    run = call("alice", "POST", f"/workflows/{flow['id']}/runs", {"action": "plan"}).json()
    acme["grant"]("bob", "developer", project_id=engine["team"]["id"])
    acme["grant"]("carol", "developer", project_id=engine["team"]["id"])
    gate = f"/workflow-runs/{run['id']}/nodes/gate/approvals"
    assert call("bob", "POST", gate).status_code == 403
    assert call("carol", "POST", gate).status_code == 200
    assert call("alice", "POST", gate).status_code == 200  # owner: deployments:approve
    missing = f"/workflow-runs/{run['id']}/nodes/nope/approvals"
    assert call("alice", "POST", missing).status_code == 404


def test_another_projects_runs_are_404(acme, engine):
    call = acme["call"]
    flow = call("alice", "POST", "/workflows", _flow(project="other")).json()
    run = call("alice", "POST", f"/workflows/{flow['id']}/runs", {"action": "plan"}).json()
    acme["grant"]("bob", "developer", project_id=engine["team"]["id"])
    assert call("bob", "GET", f"/workflow-runs/{run['id']}").status_code == 404
    assert call("bob", "GET", "/workflow-runs").json()["items"] == []


def test_a_retried_rollback_needs_destroy_where_its_target_deploys(acme, engine, sqlite_db):
    """Only the rollback is reset; its target, in another project, still decides."""
    from src.workflows.infrastructure.models import WorkflowRunNode

    call = acme["call"]
    steps = {
        "net": {"stack_name": "vpc", "environment": "dev", "squad": "other"},
        "rb": {"kind": "rollback", "target": "net", "needs": ["net"], "when": "failure"},
    }
    flow = {"name": "rb", "project": "team", "definition": {"environments": steps}}
    created = call("alice", "POST", "/workflows", flow).json()
    run = call("alice", "POST", f"/workflows/{created['id']}/runs", {"action": "plan"}).json()
    node = sqlite_db.query(WorkflowRunNode).filter_by(run_id=int(run["id"]), key="rb").one()
    node.status = "FAILED"
    sqlite_db.commit()
    acme["grant"]("bob", "developer", project_id=engine["team"]["id"])
    retry = f"/workflow-runs/{run['id']}/nodes/rb/retries"
    assert call("bob", "POST", retry).status_code == 403
    assert call("alice", "POST", retry).status_code == 200


def test_a_reader_cannot_advance_a_run(acme, engine):
    call = acme["call"]
    flow = call("alice", "POST", "/workflows", _flow()).json()
    run = call("alice", "POST", f"/workflows/{flow['id']}/runs", {"action": "plan"}).json()
    acme["grant"]("bob", "auditor", project_id=engine["team"]["id"])
    assert call("bob", "GET", f"/workflow-runs/{run['id']}").status_code == 200
    assert call("bob", "POST", f"/workflow-runs/{run['id']}/advances").status_code == 403


def test_retrying_a_cancelled_run_needs_workflows_write(acme, engine, sqlite_db):
    from src.workflows.infrastructure.models import WorkflowRunNode

    call = acme["call"]
    runner = {"key": "runner", "name": "Runner", "permissions": ["workflows:read", "workflows:run"]}
    assert call("alice", "POST", "/roles", runner).status_code == 201
    flow = call("alice", "POST", "/workflows", _flow()).json()
    run = call("alice", "POST", f"/workflows/{flow['id']}/runs", {"action": "plan"}).json()
    call("alice", "POST", f"/workflow-runs/{run['id']}/cancellation")
    node = sqlite_db.query(WorkflowRunNode).filter_by(run_id=int(run["id"]), key="net").one()
    node.status = "FAILED"
    sqlite_db.commit()
    acme["grant"]("bob", "runner", project_id=engine["team"]["id"])
    retry = f"/workflow-runs/{run['id']}/nodes/net/retries"
    assert call("bob", "POST", retry).status_code == 403
    assert call("alice", "POST", retry).status_code == 200
