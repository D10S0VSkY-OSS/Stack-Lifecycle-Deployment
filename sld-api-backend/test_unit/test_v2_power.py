# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Power off and on in /api/v2: routes, permission, protection, plan, restore, schedules."""
# ruff: noqa: F811  (pytest fixtures imported from test_v2_deployments)

import asyncio
import uuid
from types import SimpleNamespace

import pytest

from src.deploy.application import scheduled_actions
from src.deploy.domain.power import merge_saved, targets_of
from src.deploy.infrastructure import job_desk, power_states
from src.deploy.infrastructure.job_desk import SqlJobDesk
from src.deploy.infrastructure.remote_state import HttpRemoteState
from src.scheduler.infrastructure import runner
from src.tenancy.infrastructure.v1_scope import bind_workspace
from test_unit.test_v2_deployments import deployment, queued  # noqa: F401

STATE = {
    "resources": [
        {"mode": "managed", "type": "aws_instance", "name": "web",
         "instances": [{"attributes": {"id": "i-1"}}]},
        {"mode": "managed", "type": "aws_autoscaling_group", "name": "g",
         "instances": [{"index_key": 0, "attributes": {"id": "g", "min_size": 1}}]},
        {"mode": "managed", "type": "aws_db_instance", "name": "member",
         "instances": [{"attributes": {"id": "db", "cluster_identifier": "c"}}]},
        {"mode": "managed", "type": "google_compute_instance", "name": "vm",
         "instances": [{"attributes": {"id": "vm"}}]},
        {"mode": "data", "type": "aws_ami", "name": "a", "instances": [{"attributes": {}}]},
    ]
}  # fmt: skip


def _key():
    return {"Idempotency-Key": f"k-{uuid.uuid4()}"}


def _power(acme, who, deployment, segment, key=None):
    headers = acme["people"][who][1] | (key or _key())
    return acme["call"](who, "POST", f"/deployments/{deployment.id}/{segment}", None, headers)


def _role(acme, key, *permissions):
    body = {"key": key, "name": key, "permissions": list(permissions)}
    assert acme["call"]("alice", "POST", "/roles", body).status_code == 201


def test_power_is_queued_once_per_key(acme, deployment, queued):
    key = _key()
    first = _power(acme, "alice", deployment, "power-offs", key)
    assert first.status_code == 202 and first.json()["action"] == "power_off"
    replay = _power(acme, "alice", deployment, "power-offs", key)
    assert replay.json()["task_id"] == first.json()["task_id"]
    assert queued == [("power_off", deployment.id, "alice")]


def test_power_needs_deployments_power(acme, deployment, queued):
    _role(acme, "applier", "deployments:read", "deployments:plan", "deployments:apply")
    acme["grant"]("bob", "applier")
    acme["grant"]("carol", "auditor")
    for who in ("bob", "carol"):
        for segment in ("power-offs", "power-ons"):
            assert _power(acme, who, deployment, segment).status_code == 403
    assert queued == []


def test_a_developer_may_power(acme, deployment, queued):
    acme["grant"]("bob", "developer")
    assert _power(acme, "bob", deployment, "power-ons").status_code == 202


def test_a_protected_deployment_is_powered_off_but_never_destroyed(
    acme,
    deployment,
    queued,
    sqlite_db,
):
    deployment.protected = True
    sqlite_db.commit()
    assert _power(acme, "alice", deployment, "power-offs").status_code == 202
    assert _power(acme, "alice", deployment, "destroys").status_code == 409


def test_no_drift_check_while_off(acme, deployment, queued, sqlite_db):
    deployment.power_status = "off"
    sqlite_db.commit()
    refused = _power(acme, "alice", deployment, "drifts")
    assert refused.status_code == 409 and "POWERED_OFF" in refused.text
    assert queued == []


def test_the_power_plan_lists_what_is_touched(acme, deployment, monkeypatch):
    monkeypatch.setattr(HttpRemoteState, "read", lambda self, key: STATE)
    plan = acme["call"]("alice", "GET", f"/deployments/{deployment.id}/power-plan")
    assert plan.status_code == 200
    effects = {r["address"]: r["effect"] for r in plan.json()["resources"]}
    assert effects == {
        "aws_instance.web": "stop",
        "aws_autoscaling_group.g[0]": "scale_to_zero",
        "aws_db_instance.member": "unsupported",  # Aurora member: its cluster stops it
        "google_compute_instance.vm": "unsupported",
    }


def test_targets_and_merge():
    assert [t.address for t in targets_of(None)] == []
    assert merge_saved({"a": {"min_size": 2}}, {}) == {"a": {"min_size": 2}}
    assert merge_saved({"a": {"min_size": 2}}, {"a": {"min_size": 3}}) == {"a": {"min_size": 3}}


def _finished(power, state="SUCCESS"):
    return SimpleNamespace(state=state, result={"command": "power_off", "power": power})


def test_power_off_saves_and_power_on_restores_exactly(
    acme,
    deployment,
    sqlite_db,
    monkeypatch,
):
    sent = []

    async def no_secrets(*args, **kwargs):
        return {}

    deployment.stack_branch, deployment.state_key = "main", "ws-acme--net"
    sqlite_db.commit()
    bind_workspace(sqlite_db, deployment.workspace_id)  # as the dispatcher's session is
    monkeypatch.setattr(job_desk, "check_prefix", no_secrets)
    monkeypatch.setattr(job_desk, "resolve_git_token", lambda *a: "")
    monkeypatch.setattr(job_desk, "stack", lambda db, stack_name: _stack())
    for action in ("power_off", "power_on"):
        monkeypatch.setitem(job_desk.QUEUES, action, _enqueue(sent, action))
    off = asyncio.run(
        scheduled_actions.run_scheduled_action(SqlJobDesk(sqlite_db), deployment.id, "power_off")
    )
    saved = {"aws_autoscaling_group.g[0]": {"min_size": 2, "desired_capacity": 3}}
    report = {"status": "off", "resources": [], "saved": saved}
    # learned on the dispatcher tick, with nobody polling the task
    assert power_states.settle_pending(sqlite_db, lambda task: _finished(report)) == 1
    assert power_states.settle_pending(sqlite_db, lambda task: _finished(report)) == 0
    sqlite_db.refresh(deployment)
    assert (off, deployment.power_status) == ("t-1", "off")
    # a second power off finds everything at 0 and reports nothing to save
    again = scheduled_actions.run_scheduled_action(
        SqlJobDesk(sqlite_db), deployment.id, "power_off"
    )
    assert power_states.learn(
        sqlite_db, asyncio.run(again), "SUCCESS", {"power": {"status": "off"}}
    )
    asyncio.run(
        scheduled_actions.run_scheduled_action(SqlJobDesk(sqlite_db), deployment.id, "power_on")
    )
    assert sent[-1] == ("power_on", saved)


def test_power_on_restores_an_unlearned_power_off(acme, deployment, sqlite_db, monkeypatch):
    """Off then on before any poll or tick: the off result is learned first."""
    sent = []

    async def no_secrets(*args, **kwargs):
        return {}

    deployment.stack_branch, deployment.state_key = "main", "ws-acme--net"
    sqlite_db.commit()
    bind_workspace(sqlite_db, deployment.workspace_id)
    saved = {"aws_ecs_service.api": {"desired_count": 4}}
    report = {"status": "off", "resources": [], "saved": saved}
    monkeypatch.setattr(job_desk, "check_prefix", no_secrets)
    monkeypatch.setattr(job_desk, "resolve_git_token", lambda *a: "")
    monkeypatch.setattr(job_desk, "stack", lambda db, stack_name: _stack())
    monkeypatch.setattr(job_desk, "task_result", lambda task: _finished(report))
    for action in ("power_off", "power_on"):
        monkeypatch.setitem(job_desk.QUEUES, action, _enqueue(sent, action))
    asyncio.run(
        scheduled_actions.run_scheduled_action(SqlJobDesk(sqlite_db), deployment.id, "power_off")
    )
    asyncio.run(
        scheduled_actions.run_scheduled_action(SqlJobDesk(sqlite_db), deployment.id, "power_on")
    )
    assert sent[-1] == ("power_on", saved)


def _enqueue(sent: list, action: str):
    def enqueue(params, _db):
        sent.append((action, params.power_restore))
        return f"t-{len(sent)}"

    return enqueue


def _stack():
    return SimpleNamespace(
        git_repo="https://git/x", tf_version="1.6.5", iac_type="terraform", engine_options={}
    )


def test_an_apply_makes_the_power_status_unknown(acme, deployment, sqlite_db):
    deployment.power_status = "off"
    sqlite_db.commit()
    power_states.forget_after(sqlite_db, deployment.id, "apply")
    sqlite_db.refresh(deployment)
    assert deployment.power_status == "unknown"


@pytest.mark.parametrize("action", ["power_off", "power_on"])
def test_a_schedule_dispatches_power_to_its_deployment(monkeypatch, action):
    seen = []

    async def run(db, deploy_id, action, username):
        seen.append((deploy_id, action, username))
        return "t-1"

    monkeypatch.setattr(runner, "run_scheduled_action", run)
    item = {"target_kind": "deploy", "action": action, "target_id": 7}
    assert asyncio.run(runner.dispatch_action(None, item, "alice")) == "t-1"
    assert seen == [(7, action, "alice")]
    assert runner.PERMISSIONS[action] == "deployments:power"
    with pytest.raises(runner.ScheduleRefused):
        asyncio.run(runner.dispatch_action(None, {**item, "target_kind": "policy"}, "a"))


def test_scheduling_power_needs_deployments_power(acme, deployment):
    body = {"action": "power_off", "cron": "0 20 * * 1-5", "deployment_id": deployment.id}
    _role(acme, "scheduler", "deployments:read", "schedules:write", "deployments:apply")
    acme["grant"]("bob", "scheduler")
    assert acme["call"]("bob", "POST", "/schedules", body).status_code == 403
    created = acme["call"]("alice", "POST", "/schedules", {**body, "timezone": "Europe/Madrid"})
    assert created.status_code == 201 and created.json()["action"] == "power_off"


@pytest.mark.parametrize(
    ("state", "result", "expected"),
    [
        ("SUCCESS", {"rc": 0, "power": {"status": "off"}}, "succeeded"),
        ("SUCCESS", {"rc": 1, "power": {"status": "partial"}}, "partial"),
        ("SUCCESS", {"rc": 1, "power": {"status": "unknown"}}, "failed"),
        ("SUCCESS", {"rc": 0, "stdout": []}, "succeeded"),  # not a power job
        ("FAILURE", None, "failed"),
        (None, None, None),
    ],
)
def test_a_power_run_with_failed_resources_is_never_succeeded(state, result, expected):
    from src.scheduler.infrastructure.repositories import _final_of

    def read(task_id):
        return SimpleNamespace(result=result)

    assert _final_of(state, read, "t-1") == expected
