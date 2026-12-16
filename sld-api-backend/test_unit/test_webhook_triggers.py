# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Incoming webhooks: who may call, what it runs, and as whom."""

import hashlib
import hmac
import json
import time

import pytest

from src.composition.api_v2 import PREFIX
from src.deploy.infrastructure.models import Deploy
from src.webhooks.domain.signature import signature
from src.webhooks.infrastructure.http import inbound_routes
from src.webhooks.infrastructure.models import WebhookCall
from src.workflows.infrastructure.models import WorkflowRun
from test_unit.test_run_flows import _post, broker, place  # noqa: F401  fixtures


def _sent(broker):  # noqa: F811
    """What was queued after the target's own first job."""
    return broker.sent[1:]


@pytest.fixture
def target(acme, place, broker, sqlite_db):  # noqa: F811
    made = _post(acme, "/deployments", place | {"name": "db"})
    assert made.status_code == 201, made.text
    broker.locks.keys.clear()  # its first job is over
    return sqlite_db.query(Deploy).one()


def _trigger(acme, target, who="alice", **fields):
    body = {"name": "ci", "target_kind": "deployment", "target_id": target.id, "action": "plan"}
    return acme["call"](who, "POST", "/webhook-triggers", body | fields)


@pytest.fixture
def send(v2_client):
    def call(trigger, payload=None, headers=None, secret=None):
        auth = {"Authorization": f"Bearer {secret or trigger['secret']}"}
        body = json.dumps(payload or {}).encode()
        return v2_client.post(trigger["path"], content=body, headers=auth | (headers or {}))

    return call


def test_a_call_runs_the_action_as_its_owner(acme, target, send, broker):  # noqa: F811
    trigger = _trigger(acme, target).json()
    answer = send(trigger)
    assert answer.status_code == 202, answer.text
    assert answer.json()["status"] == "accepted"
    ((name, job),) = _sent(broker)
    assert name == "pipeline Plan" and job["user"] == "alice"
    (call,) = acme["call"]("alice", "GET", f"/webhook-triggers/{trigger['id']}/calls").json()[
        "items"
    ]
    assert call["status"] == "accepted" and call["ref"] == "t-2"
    (listed,) = acme["call"]("alice", "GET", "/webhook-triggers").json()["items"]
    assert "secret" not in listed and listed["path"].startswith(f"{PREFIX}/hooks/")


def test_every_way_to_prove_the_secret(acme, target, v2_client):
    trigger = _trigger(acme, target, action="plan", branch="main").json()
    body, secret = b'{"ref": "refs/heads/other"}', trigger["secret"]
    now = str(int(time.time()))
    github = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    own = {"X-SLD-Timestamp": now, "X-SLD-Signature": signature(secret, now, body)}
    stale = str(int(time.time()) - 3600)
    good = [{"X-Gitlab-Token": secret}, {"X-Hub-Signature-256": github}, own]
    bad = [
        {},
        {"Authorization": "Bearer nope"},
        {"Authorization": f"Basic {secret}"},
        {"X-Gitlab-Token": "nope"},
        {"X-Hub-Signature-256": github[:-1] + "x"},
        {"X-SLD-Signature": own["X-SLD-Signature"]},
        {"X-SLD-Timestamp": stale, "X-SLD-Signature": signature(secret, stale, body)},
        # A wrong signature is not rescued by another header.
        {"X-SLD-Signature": "sha256=0", "Authorization": f"Bearer {secret}"},
    ]
    for headers in good:
        assert v2_client.post(trigger["path"], content=body, headers=headers).status_code == 202
    answers = [v2_client.post(trigger["path"], content=body, headers=h) for h in bad]
    assert {a.status_code for a in answers} == {401}
    tampered = v2_client.post(trigger["path"], content=body + b" ", headers=own)
    assert tampered.status_code == 401


def test_outsiders_learn_nothing_and_write_nothing(acme, target, send, sqlite_db):
    trigger = _trigger(acme, target).json()
    elsewhere = dict(trigger, path=trigger["path"].rsplit("/", 1)[0] + "/999")
    unknown = dict(trigger, path=f"{PREFIX}/hooks/00000000-0000-0000-0000-000000000000/1")
    answers = [send(elsewhere), send(unknown), send(trigger, secret="nope")]
    acme["call"]("alice", "PATCH", f"/webhook-triggers/{trigger['id']}", {"enabled": False})
    answers.append(send(trigger))
    assert {(a.status_code, a.json()["detail"]) for a in answers} == {
        (401, "not a valid webhook call")
    }
    assert sqlite_db.query(WebhookCall).count() == 0


def test_the_same_call_runs_once(acme, target, send, broker):  # noqa: F811
    trigger, same = _trigger(acme, target).json(), {"X-GitHub-Delivery": "d-1"}
    assert send(trigger, headers=same).json()["status"] == "accepted"
    again = send(trigger, headers=same)
    assert (again.status_code, again.json()["status"]) == (200, "duplicate")
    assert len(_sent(broker)) == 1


def test_a_refused_call_can_be_sent_again(acme, target, send, broker):  # noqa: F811
    trigger, same = _trigger(acme, target).json(), {"Idempotency-Key": "k"}
    broker.down = True
    assert send(trigger, headers=same).status_code == 409
    broker.down = False
    assert send(trigger, headers=same).json()["status"] == "accepted"


def test_only_its_branch_and_never_a_ping(acme, target, send, broker):  # noqa: F811
    trigger = _trigger(acme, target, branch="main").json()
    assert send(trigger, {"ref": "refs/heads/dev"}).json()["status"] == "ignored"
    ping = send(trigger, {"ref": "refs/heads/main"}, {"X-GitHub-Event": "ping"})
    assert ping.json()["status"] == "ignored" and _sent(broker) == []
    assert send(trigger, {"ref": "refs/heads/main"}).json()["status"] == "accepted"


def test_limits(acme, target, send, monkeypatch):
    trigger = _trigger(acme, target, branch="main").json()
    monkeypatch.setattr(inbound_routes, "PER_MINUTE", 2)
    assert [send(trigger).status_code for _ in range(3)] == [202, 202, 429]
    assert send(trigger, {"x": "y" * inbound_routes.MAX_BODY}).status_code == 413


def test_a_call_is_never_an_approval(acme, target, send, broker, sqlite_db):  # noqa: F811
    """alice owns the workspace and could approve; a call with her trigger cannot."""
    trigger = _trigger(acme, target, action="apply").json()
    target.requires_approval, target.approved = True, False
    sqlite_db.commit()
    refused = send(trigger)
    assert refused.status_code == 409 and _sent(broker) == []
    assert "APPROVAL" not in refused.text
    (call,) = acme["call"]("alice", "GET", f"/webhook-triggers/{trigger['id']}/calls").json()[
        "items"
    ]
    assert call["status"] == "refused" and "approv" in call["detail"].lower()


def test_making_or_resuming_one_needs_the_action_itself(acme, target):
    """A role with integrations:write but no right to destroy cannot get one that does."""
    role = {
        "key": "hooks",
        "name": "Hooks",
        "permissions": ["integrations:read", "integrations:write", "deployments:read"],
    }
    assert acme["call"]("alice", "POST", "/roles", role).status_code == 201
    acme["grant"]("bob", "hooks")
    assert _trigger(acme, target, who="bob", action="destroy").status_code == 403
    made = _trigger(acme, target, action="destroy").json()
    path = f"/webhook-triggers/{made['id']}"
    assert acme["call"]("bob", "PATCH", path, {"enabled": False}).status_code == 200
    assert acme["call"]("bob", "PATCH", path, {"enabled": True}).status_code == 403
    missing = {"name": "x", "target_kind": "deployment", "target_id": 999, "action": "plan"}
    assert acme["call"]("alice", "POST", "/webhook-triggers", missing).status_code == 404


def test_it_stops_working_when_its_owner_leaves(acme, target, send, broker, sqlite_db):  # noqa: F811
    trigger = _trigger(acme, target).json()
    acme["people"]["alice"][0].is_active = False
    sqlite_db.commit()
    assert send(trigger).status_code == 409 and _sent(broker) == []


def test_a_workflow_takes_only_the_variables_it_allows(acme, target, send, broker, sqlite_db):  # noqa: F811
    step = {"stack_name": "aws_vpc", "environment": "dev"}
    flow = {"name": "net", "project": "team", "definition": {"environments": {"net": step}}}
    made = acme["call"]("alice", "POST", "/workflows", flow).json()
    trigger = _trigger(
        acme, target, target_kind="workflow", target_id=int(made["id"]), variables=["tag", "size"]
    ).json()
    sent = {"variables": {"tag": "v2", "admin": True, "size": {"nested": 1}}}
    answer = send(trigger, sent)
    assert answer.json()["status"] == "accepted", answer.text
    run = sqlite_db.query(WorkflowRun).one()
    assert (run.variables, run.username, run.action) == ({"tag": "v2"}, "alice", "plan")
    assert len(_sent(broker)) == 1


def test_an_apply_workflow_waits_for_a_steps_approval(acme, target, send, broker, sqlite_db):  # noqa: F811
    step = {"stack_name": "aws_vpc", "environment": "dev"}
    flow = {"name": "net", "project": "team", "definition": {"environments": {"net": step}}}
    made = acme["call"]("alice", "POST", "/workflows", flow).json()
    trigger = _trigger(
        acme, target, target_kind="workflow", target_id=int(made["id"]), action="apply"
    ).json()
    assert send(trigger).json()["status"] == "accepted"
    row = sqlite_db.query(Deploy).filter(Deploy.workflow_node_key == "net").one()
    row.requires_approval, row.approved = True, False
    sqlite_db.commit()
    broker.locks.keys.clear()
    assert send(trigger).status_code == 409 and len(_sent(broker)) == 1
