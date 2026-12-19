# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/deployments and their runs (cross-tenant cases live in the suite)."""

import uuid

import pytest

from src.deploy.infrastructure.http import actions
from src.deploy.infrastructure.models import Deploy
from src.shared.helpers import get_data
from src.stacks.infrastructure.models import Stack
from src.tenancy.infrastructure.models import WorkspaceRow
from test_unit.test_job_payload import FakeRedis


@pytest.fixture
def queued(monkeypatch):
    """The queue: every dispatched run, in order; the deploy lock lives in a fake Redis."""
    sent = []

    async def dispatch(db, item, username):
        sent.append((item["action"], item["target_id"], username))
        return f"task-{len(sent)}"

    monkeypatch.setattr(actions, "dispatch_action", dispatch)
    monkeypatch.setattr(get_data, "r", FakeRedis())
    return sent


@pytest.fixture
def deployment(acme, sqlite_db):
    workspace = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    stack = Stack(
        workspace_id=workspace.id,
        stack_name="vpc",
        var_json={},
        git_repo="https://git/x",
        branch="main",
        tf_version="1.6.5",
    )
    sqlite_db.add(stack)
    row = Deploy(
        workspace_id=workspace.id,
        name="net",
        stack_name="vpc",
        squad="team",
        environment="dev",
        username="alice",
        user_id=acme["people"]["alice"][0].id,
        variables={"region": "eu-west-1"},
        project_path="envs/dev",
        tfvar_file="dev.tfvars",
        policy_decision={"decision": "denied", "reasons": ["region"], "phase": "admission"},
    )
    sqlite_db.add(row)
    sqlite_db.commit()
    return row


def _key():
    return {"Idempotency-Key": f"k-{uuid.uuid4()}"}


def _act(acme, who, deployment, segment, key, body=None):
    headers = acme["people"][who][1] | key
    return acme["call"](who, "POST", f"/deployments/{deployment.id}/{segment}", body, headers)


def test_read_update_and_delete(acme, deployment, queued):
    call = acme["call"]
    listed = call("alice", "GET", "/deployments").json()
    assert [d["name"] for d in listed["items"]] == ["net"] and listed["next_cursor"] is None
    got = call("alice", "GET", f"/deployments/{deployment.id}").json()
    assert got["stack"] == "vpc" and got["project"] == "team" and got["has_webhook"] is False
    assert (got["project_path"], got["tfvar_file"]) == ("envs/dev", "dev.tfvars")
    assert got["policy_decision"]["decision"] == "denied"
    variables = call("alice", "GET", f"/deployments/{deployment.id}/variables").json()
    assert variables == {"variables": {"region": "eu-west-1"}}
    changed = call("alice", "PATCH", f"/deployments/{deployment.id}", {"tags": ["prod"]})
    assert changed.status_code == 200, changed.text
    assert changed.json()["tags"] == ["prod"] and queued == []
    assert call("alice", "DELETE", f"/deployments/{deployment.id}").status_code == 204
    assert call("alice", "GET", f"/deployments/{deployment.id}").status_code == 404
    actions = [e["action"] for e in call("alice", "GET", "/activity").json()["items"]]
    assert f"Delete Deployment {deployment.name}" in actions


def test_a_run_is_queued_once_per_key(acme, deployment, queued):
    key = _key()
    first = _act(acme, "alice", deployment, "plans", key)
    assert first.status_code == 202, first.text
    assert first.json()["task_id"] == "task-1" and first.json()["action"] == "plan"
    assert first.headers["location"].endswith("/workspaces/acme/tasks/task-1")
    get_data.r.keys.clear()  # the job released the lock
    again = _act(acme, "alice", deployment, "plans", key)
    assert again.status_code == 202 and again.json() == first.json()
    assert queued == [("plan", deployment.id, "alice")]


def test_a_key_reused_for_another_request_is_422(acme, deployment, queued):
    key = _key()
    assert _act(acme, "alice", deployment, "approvals", key, {"approve": True}).status_code == 200
    reused = _act(acme, "alice", deployment, "approvals", key, {"approve": False})
    assert reused.status_code == 422
    assert reused.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"


def test_a_key_is_per_caller_and_a_replay_asks_again(acme, deployment, queued):
    key = _key()
    binding = acme["grant"]("bob", "developer")
    assert _act(acme, "bob", deployment, "plans", key).status_code == 202
    get_data.r.keys.clear()
    acme["grant"]("carol", "auditor")
    assert _act(acme, "carol", deployment, "plans", key).status_code == 403  # not bob's answer
    member = acme["member_id"]("bob")
    binding_id = binding["bindings"][0]["id"]
    gone = acme["call"]("alice", "DELETE", f"/members/{member}/bindings/{binding_id}")
    assert gone.status_code == 204, gone.text
    assert _act(acme, "bob", deployment, "plans", key).status_code in (403, 404)
    assert len(queued) == 1


def test_a_run_needs_a_key(acme, deployment, queued):
    refused = acme["call"]("alice", "POST", f"/deployments/{deployment.id}/plans")
    assert refused.status_code == 422 and queued == []


def test_a_busy_deployment_is_409_and_frees_the_key(acme, deployment, queued):
    key = _key()
    assert _act(acme, "alice", deployment, "applies", key).status_code == 202
    busy = _act(acme, "alice", deployment, "destroys", _key())
    assert busy.status_code == 409 and len(queued) == 1


def test_a_reader_cannot_run_anything(acme, deployment, queued):
    acme["grant"]("bob", "auditor")
    assert acme["call"]("bob", "GET", f"/deployments/{deployment.id}").status_code == 200
    for segment in ("plans", "applies", "destroys", "drifts"):
        assert _act(acme, "bob", deployment, segment, _key()).status_code == 403
    assert queued == []


def test_a_protected_deployment_is_never_destroyed(acme, deployment, queued, sqlite_db):
    deployment.protected = True
    sqlite_db.commit()
    assert _act(acme, "alice", deployment, "destroys", _key()).status_code == 409
    assert acme["call"]("alice", "DELETE", f"/deployments/{deployment.id}").status_code == 409
    assert queued == []


def test_an_apply_waits_for_approval(acme, deployment, queued, sqlite_db):
    deployment.requires_approval = True
    sqlite_db.commit()
    acme["grant"]("bob", "developer")  # deployments:apply, not :approve
    refused = _act(acme, "bob", deployment, "applies", _key())
    assert refused.status_code == 403 and "APPROVAL_REQUIRED" in refused.text
    assert _act(acme, "bob", deployment, "approvals", _key(), {}).status_code == 403
    approved = _act(acme, "alice", deployment, "approvals", _key(), {"approve": True})
    assert approved.status_code == 200 and approved.json()["approved_by"] == "alice"
    assert _act(acme, "bob", deployment, "applies", _key()).status_code == 202
    assert queued == [("apply", deployment.id, "bob")]
    log = acme["call"]("alice", "GET", "/activity").json()["items"]
    done = {(e["username"], e["action"]) for e in log if "Deployment" in e["action"]}
    name = deployment.name
    assert {("alice", f"Approve Deployment {name}"), ("bob", f"Apply Deployment {name}")} <= done


@pytest.fixture
def launcher(monkeypatch):
    """launch_deployment's queue and provider lookup, faked."""
    from src.deploy.infrastructure import job_desk

    sent = []

    async def no_secrets(*_args, **_kwargs):
        return {}

    def queue(kind):
        def send(params, _db):
            sent.append(params)
            return f"{kind}-{len(sent)}"

        return send

    monkeypatch.setattr(job_desk, "check_prefix", no_secrets)
    monkeypatch.setitem(job_desk.QUEUES, "apply", queue("task"))
    monkeypatch.setitem(job_desk.QUEUES, "plan", queue("plan"))
    monkeypatch.setattr(job_desk.SqlJobDesk, "scan", lambda *a: None)
    monkeypatch.setattr(job_desk.SqlJobDesk, "mirror_schedules", lambda *a: None)
    monkeypatch.setattr(get_data, "r", FakeRedis())
    return sent


def test_create_in_a_project_environment(acme, deployment, launcher):
    call = acme["call"]
    project = call("alice", "POST", "/projects", {"name": "Payments"}).json()
    env = call("alice", "POST", "/environments", {"name": "prod", "project": project["id"]})
    body = {"name": "db", "stack": "vpc", "project": "payments", "environment": env.json()["id"]}
    created = call("alice", "POST", "/deployments", body)
    assert created.status_code == 201, created.text
    out = created.json()
    assert created.headers["location"].endswith(f"/deployments/{out['id']}")
    assert out["project_id"] == project["id"] and out["environment_id"] == env.json()["id"]
    assert out["action"] == "Apply" and out["task_id"] == "task-1"
    assert launcher[0].squad == "payments" and launcher[0].environment == "payments-prod"


def test_a_plan_only_create_runs_a_plan(acme, deployment, launcher):
    call = acme["call"]
    call("alice", "POST", "/projects", {"name": "Payments"})
    env = call("alice", "POST", "/environments", {"name": "dev"}).json()
    body = {"name": "db", "stack": "vpc", "project": "payments", "environment": env["id"]}
    out = call("alice", "POST", "/deployments", body | {"plan_only": True}).json()
    assert out["action"] == "Plan" and out["task_id"] == "plan-1"
    assert out["requires_approval"] is False


def test_create_needs_apply_where_it_lands(acme, deployment, launcher):
    acme["grant"]("bob", "auditor")
    env = acme["call"]("alice", "POST", "/environments", {"name": "qa"}).json()
    body = {"name": "db", "stack": "vpc", "project": "team", "environment": env["id"]}
    assert acme["call"]("bob", "POST", "/deployments", body).status_code == 403
    assert launcher == []


def test_a_clone_takes_secrets_only_from_a_deployment_you_may_change(acme, deployment, launcher):
    from src.stack_forms.domain.secrets import PLACEHOLDER

    call = acme["call"]
    payments = call("alice", "POST", "/projects", {"name": "Payments"}).json()
    env = call("alice", "POST", "/environments", {"name": "prod"}).json()
    acme["grant"]("bob", "finops")  # reads the team deployment, changes none
    acme["grant"]("bob", "developer", project_id=payments["id"])
    body = {
        "name": "copy",
        "stack": "vpc",
        "project": "payments",
        "environment": env["id"],
        "variables": {"region": PLACEHOLDER},
        "source_deployment_id": deployment.id,
    }
    created = call("bob", "POST", "/deployments", body)
    assert created.status_code == 201, created.text
    assert len(launcher) == 1 and "eu-west-1" not in str(launcher[0].variables)
    alice = call("alice", "POST", "/deployments", body | {"name": "copy2"})
    assert alice.status_code == 201 and "eu-west-1" in str(launcher[1].variables)


def test_a_stack_of_another_project_is_404(acme, deployment, launcher, sqlite_db):
    from src.stacks.infrastructure.models import Stack

    call = acme["call"]
    call("alice", "POST", "/projects", {"name": "Payments"})
    other = call("alice", "POST", "/projects", {"name": "Other"}).json()
    stack = sqlite_db.query(Stack).filter_by(stack_name="vpc").one()
    stack.squad_access, stack.project_ids = ["other"], [other["id"]]
    sqlite_db.commit()
    env = call("alice", "POST", "/environments", {"name": "prod"}).json()
    body = {"name": "db", "stack": "vpc", "project": "payments", "environment": env["id"]}
    assert call("alice", "POST", "/deployments", body).status_code == 404
    assert launcher == []


def test_protection_is_toggled_on_its_own_sub_resource(acme, deployment, queued):
    call, path = acme["call"], f"/deployments/{deployment.id}"
    on = call("alice", "PUT", f"{path}/protection", {"protected": True})
    assert on.status_code == 200 and on.json()["protected"] is True
    assert call("alice", "PATCH", path, {"tags": ["x"]}).status_code == 409
    off = call("alice", "PUT", f"{path}/protection", {"protected": False})
    assert off.json()["protected"] is False
    acme["grant"]("bob", "auditor")
    assert call("bob", "PUT", f"{path}/protection", {"protected": True}).status_code == 403


def test_only_an_approver_lifts_the_approval_requirement(acme, deployment, queued):
    call, path = acme["call"], f"/deployments/{deployment.id}/approval-requirement"
    acme["grant"]("bob", "developer")
    on = call("bob", "PUT", path, {"requires_approval": True})
    assert on.status_code == 200 and on.json()["requires_approval"] is True
    assert call("bob", "PUT", path, {"requires_approval": False}).status_code == 403
    assert call("alice", "PUT", path, {"requires_approval": False}).status_code == 200


def test_a_create_without_a_path_runs_in_the_stack_folder(acme, deployment, launcher, sqlite_db):
    sqlite_db.query(Stack).filter_by(stack_name="vpc").one().project_path = "stacks/vpc"
    sqlite_db.commit()
    call = acme["call"]
    call("alice", "POST", "/projects", {"name": "Payments"})
    env = call("alice", "POST", "/environments", {"name": "dev"}).json()
    body = {"name": "db", "stack": "vpc", "project": "payments", "environment": env["id"]}
    created = call("alice", "POST", "/deployments", body)
    assert created.status_code == 201, created.text
    assert launcher[0].project_path == "stacks/vpc"
    assert sqlite_db.get(Deploy, created.json()["id"]).project_path == "stacks/vpc"


def test_a_run_of_a_deployment_without_a_path_uses_the_stack_folder(monkeypatch):
    import asyncio
    from types import SimpleNamespace

    from src.deploy.application import scheduled_actions
    from src.deploy.infrastructure import job_desk

    async def no_secrets(*_args, **_kwargs):
        return {}

    stack = SimpleNamespace(
        git_repo="https://git/x", iac_type="terragrunt", engine_options={},
        tf_version="0.77.22", project_path="terragrunt-s3",
    )  # fmt: skip
    monkeypatch.setattr(job_desk, "stack", lambda db, stack_name: stack)
    monkeypatch.setattr(job_desk, "check_prefix", no_secrets)
    monkeypatch.setattr(job_desk, "resolve_git_token", lambda *a: "")
    row = SimpleNamespace(
        state_key="ws-a--b", name="tg-logs", stack_name="tg", environment="dev",
        squad="data", stack_branch="main", tf_version="", variables={},
        tfvar_file="", project_path="",
    )  # fmt: skip
    params = asyncio.run(scheduled_actions._params(job_desk.SqlJobDesk(None), row, "alice"))
    assert params.project_path == "terragrunt-s3"
