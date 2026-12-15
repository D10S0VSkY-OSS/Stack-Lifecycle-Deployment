# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Deployments, imports and workflow runs from the request to the queued job and back.

Only the edges are faked: the broker, Redis, the worker's result and the remote state.
What reaches the worker, what is stored, and who keeps the deploy lock are the contract.
"""

import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from src.deploy.infrastructure.models import Deploy
from src.scans.infrastructure.models import ScanResult
from src.shared.helpers import get_data, push_task, task_result
from src.stacks.infrastructure.models import Stack
from src.tasks.infrastructure.models import Tasks
from src.tenancy.infrastructure.models import WorkspaceRow
from test_unit.test_job_payload import FakeRedis


@pytest.fixture
def broker(monkeypatch):
    """Jobs sent, as (task name, payload); `down` refuses the next ones."""
    state = SimpleNamespace(sent=[], scans=[], down=False, locks=FakeRedis(), results={})

    def send_task(name, args, **_options):
        if state.down:
            raise ConnectionError("broker down")
        queue = state.sent if name.startswith("pipeline") else state.scans
        queue.append((name, args[0]))
        return SimpleNamespace(task_id=f"t-{len(queue)}")

    def result_of(task_id, app=None):
        status, info = state.results.get(task_id, ("PENDING", None))
        return SimpleNamespace(
            state=status, status=status, info=info, result=info, args=None, date_done=None
        )

    monkeypatch.setattr(push_task.celery_app, "send_task", send_task)
    monkeypatch.setattr(task_result, "AsyncResult", result_of)
    monkeypatch.setattr(get_data, "worker_secret", lambda *_a, **_kw: {"data": "sealed"})
    monkeypatch.setattr(get_data, "r", state.locks)
    return state


@pytest.fixture
def place(acme, sqlite_db):
    """A stack in its own folder of the repo, and project team with environment dev."""
    workspace = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    variable = {"region": {"default": "eu-west-1"}, "name": {"default": "net"}}
    sqlite_db.add(
        Stack(
            workspace_id=workspace.id,
            stack_name="aws_vpc",
            var_json={"variable": variable},
            git_repo="https://git.example/x",
            branch="main",
            tf_version="1.6.5",
            project_path="stacks/vpc",
        )
    )
    sqlite_db.commit()
    acme["call"]("alice", "POST", "/projects", {"name": "Team"})
    env = acme["call"]("alice", "POST", "/environments", {"name": "dev"}).json()
    return {"stack": "aws_vpc", "project": "team", "environment": env["id"]}


def _post(acme, path, body=None):
    headers = acme["people"]["alice"][1] | {"Idempotency-Key": uuid.uuid4().hex}
    return acme["call"]("alice", "POST", path, body, headers)


def _import(acme, place):
    blocks = [{"address": "aws_s3_bucket.logs", "id": "acme-logs"}]
    body = place | {"name": "logs", "import_blocks": blocks, "variables": {"name": "", "size": 3}}
    return _post(acme, "/imports", body)


def test_an_import_queues_the_job_and_waits_for_approval(acme, place, broker, sqlite_db):
    queued = _import(acme, place)
    assert queued.status_code == 202, queued.text
    ((name, job),) = broker.sent
    assert name == "pipeline Import"
    assert job["variables"] == {"region": "eu-west-1", "name": "net", "size": 3}
    assert (job["project_path"], job["branch"], job["version"]) == ("stacks/vpc", "main", "1.6.5")
    assert job["import_blocks"] == [{"address": "aws_s3_bucket.logs", "id": "acme-logs"}]
    assert job["secreto"] == {"data": "sealed"} and job["squad"] == "team"
    row = sqlite_db.query(Deploy).one()
    assert (row.action, row.task_id, row.requires_approval) == ("Import", "t-1", True)
    assert row.state_key == job["state_key"] and row.username == "alice"
    task = sqlite_db.query(Tasks).one()
    assert (task.task_id, task.deploy_id, task.action) == ("t-1", row.id, "Import")


def test_an_import_nobody_can_queue_is_400_and_leaves_nothing(acme, place, broker, sqlite_db):
    broker.down = True
    failed = _import(acme, place)
    assert failed.status_code == 400 and failed.json()["detail"] == "broker down"
    assert failed.json()["error"]["code"] == "BAD_REQUEST"
    assert sqlite_db.query(Deploy).count() == 0


def test_a_deployment_is_queued_stored_and_locked(acme, place, broker, sqlite_db):
    made = _post(acme, "/deployments", place | {"name": "db", "variables": {"size": 1}})
    assert made.status_code == 201, made.text
    ((name, job),) = broker.sent
    assert name == "pipeline Deploy" and job["variables"] == {"size": 1}
    assert [n for n, _ in broker.scans] == ["iac scan"]
    assert job["project_path"] == "stacks/vpc" and job["user"] == "alice"
    row = sqlite_db.query(Deploy).one()
    assert (row.action, row.task_id, row.state_key) == ("Apply", "t-1", job["state_key"])
    assert sqlite_db.query(Tasks).one().task_name == f"aws_vpc-team-{row.environment}-db"
    assert len(broker.locks.keys) == 1
    again = _post(acme, "/deployments", place | {"name": "db"})
    assert again.status_code == 409 and len(broker.sent) == 1


def test_a_stack_that_needs_an_approver_is_planned_first(acme, place, broker, sqlite_db):
    sqlite_db.query(Stack).one().requires_admin_approval = True
    sqlite_db.commit()
    acme["grant"]("bob", "developer")
    made = acme["call"]("bob", "POST", "/deployments", place | {"name": "db"})
    assert made.status_code == 201, made.text
    assert broker.sent[0][0] == "pipeline Plan"
    assert made.json()["action"] == "Plan" and made.json()["requires_approval"] is True


def test_a_refused_deployment_keeps_its_status_and_frees_the_lock(
    acme, place, broker, sqlite_db, monkeypatch
):
    def denied(*_args):
        raise HTTPException(status_code=403, detail="POLICY_DENIED: no public buckets")

    monkeypatch.setattr(push_task, "admitted", denied)
    for path, body in (("/deployments", {}), ("/imports", {"import_blocks": [{"id": "a"}]})):
        refused = _post(acme, path, place | {"name": "db"} | body)
        assert refused.status_code == 403, refused.text
        assert refused.json()["error"]["code"] == "POLICY_DENIED"
    assert broker.locks.keys == {} and sqlite_db.query(Deploy).count() == 0


def test_an_enforced_apply_gate_stops_findings_unless_an_approver_asks(
    acme, place, broker, sqlite_db, monkeypatch
):
    monkeypatch.setenv("SLD_APPLY_GATE", "enforce")
    workspace = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    summary = json.dumps({"severity": {"critical": 1, "high": 2}})
    sqlite_db.add(
        ScanResult(
            workspace_id=workspace.id,
            provider="iac",
            scanner="trivy",
            target="aws_vpc",
            squad="team",
            environment="static",
            status="SUCCESS",
            summary=summary,
            username="alice",
        )
    )
    sqlite_db.commit()
    acme["grant"]("bob", "developer")
    body = place | {"name": "db"}
    refused = acme["call"]("bob", "POST", "/deployments", body)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "CONFLICT"
    assert "3 critical/high security finding(s)" in refused.json()["detail"]
    assert broker.sent == []
    assert acme["call"]("alice", "POST", "/deployments", body).status_code == 201


def test_an_enforced_apply_gate_stops_spend_over_budget(
    acme, place, broker, sqlite_db, monkeypatch
):
    monkeypatch.setenv("SLD_APPLY_GATE", "enforce")
    call = acme["call"]
    made = call("alice", "POST", "/budgets", {"project": "team", "amount": 10, "currency": "USD"})
    assert made.status_code == 201, made.text
    first = _post(acme, "/deployments", place | {"name": "db"}).json()
    sqlite_db.get(Deploy, int(first["id"])).cost = {"monthly": 12.5}
    sqlite_db.commit()
    acme["grant"]("bob", "developer")
    refused = call("bob", "POST", "/deployments", place | {"name": "db2"})
    assert refused.status_code == 409
    assert "estimated spend $12.50/mo exceeds its budget $10.00/mo" in refused.json()["detail"]


def _flow(**steps):
    return {"name": "net", "project": "team", "definition": {"environments": steps}}


def test_a_workflow_run_deploys_passes_outputs_and_reuses_its_deployment(
    acme, place, broker, sqlite_db, monkeypatch
):
    call = acme["call"]
    step = {"stack_name": "aws_vpc", "environment": "team-dev"}
    steps = {
        "net": step | {"variables": {"size": 2}},
        "app": step | {"needs": ["net"], "variables": {"name": "${net.outputs.vpc_id}"}},
        "told": {"kind": "notify", "needs": ["app"], "message": "done"},
    }
    flow = call("alice", "POST", "/workflows", _flow(**steps))
    assert flow.status_code == 201, flow.text
    runs = f"/workflows/{flow.json()['id']}/runs"
    run = call("alice", "POST", runs, {"action": "apply"}).json()
    ((name, job),) = broker.sent
    assert name == "pipeline Deploy" and job["name"] == f"wf-{flow.json()['id']}-net"
    assert job["variables"] == {"region": "eu-west-1", "name": "net", "size": 2}
    row = sqlite_db.query(Deploy).one()
    assert (row.workflow_node_key, row.task_id, row.state_key) == ("net", "t-1", job["state_key"])

    broker.results["t-1"] = ("SUCCESS", None)
    outputs = {"outputs": {"vpc_id": {"value": "vpc-9"}}}
    asked = []

    def state(url, **_options):
        asked.append(url)
        return SimpleNamespace(json=lambda: outputs)

    monkeypatch.setattr("requests.get", state)
    advance = f"/workflow-runs/{run['id']}/advances"
    assert call("alice", "POST", advance).status_code == 200
    assert asked[0].endswith(f"/terraform_state/{row.state_key}")
    assert broker.sent[1][1]["variables"]["name"] == "vpc-9"
    broker.results["t-2"] = ("SUCCESS", None)
    ended = call("alice", "POST", advance).json()
    assert ended["status"] == "COMPLETED"
    assert "done" in [a["action"] for a in call("alice", "GET", "/activity").json()["items"]]

    call("alice", "POST", runs, {"action": "plan"})
    assert broker.sent[2][0] == "pipeline Plan"
    assert broker.sent[2][1]["state_key"] == row.state_key
    assert sqlite_db.query(Deploy).count() == 2


def test_a_step_that_cannot_start_fails_with_its_reason(acme, place, broker, sqlite_db):
    broker.down = True
    step = {"stack_name": "aws_vpc", "environment": "team-dev"}
    flow = acme["call"]("alice", "POST", "/workflows", _flow(net=step)).json()
    run = acme["call"]("alice", "POST", f"/workflows/{flow['id']}/runs", {"action": "apply"})
    (node,) = run.json()["nodes"]
    assert (node["status"], node["error"]) == ("FAILED", "broker down")
    assert run.json()["status"] == "FAILED"


def test_reading_a_finished_task_teaches_its_deployment(acme, place, broker, sqlite_db):
    made = _post(acme, "/deployments", place | {"name": "db"}).json()
    learnt = {"command": "plan", "cost": {"monthly": 7.5}, "drift": True}
    broker.results["t-1"] = ("SUCCESS", learnt)
    read = acme["call"]("alice", "GET", "/tasks/t-1").json()
    assert read["state"] == "SUCCESS" and read["output"] == learnt
    row = sqlite_db.get(Deploy, int(made["id"]), populate_existing=True)
    assert row.cost == {"monthly": 7.5} and row.drift is True
