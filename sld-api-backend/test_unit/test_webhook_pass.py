# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The background pass: runs move on and events go out with no page open."""

import asyncio
import datetime
import json

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from src.identity.infrastructure.authz.access import decider_from_env
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.infrastructure.models import WorkspaceRow
from src.tenancy.infrastructure.v1_scope import bind_workspace
from src.webhooks.infrastructure import delivery, tick
from src.webhooks.infrastructure.models import WebhookDelivery
from src.workflows.infrastructure.advancer import advance_all
from src.workflows.infrastructure.models import WorkflowRun
from test_unit.test_rls import pg  # noqa: F401  the owner + app-role engines
from test_unit.test_run_flows import broker, place  # noqa: F401  fixtures
from test_unit.test_schedule_dispatcher import _seed


@pytest.fixture
def running(acme, place, broker, sqlite_db):  # noqa: F811
    """A run of two steps whose first one is being deployed."""
    step = {"stack_name": "aws_vpc", "environment": "dev"}
    steps = {"net": step, "app": step | {"needs": ["net"]}}
    flow = {"name": "net", "project": "team", "definition": {"environments": steps}}
    made = acme["call"]("alice", "POST", "/workflows", flow).json()
    hook = {
        "name": "x",
        "destination": {"kind": "webhook", "url": "https://1.1.1.1/"},
        "topics": ["workflow.finished"],
    }
    assert acme["call"]("alice", "POST", "/webhooks", hook).status_code == 201
    started = acme["call"]("alice", "POST", f"/workflows/{made['id']}/runs", {"action": "plan"})
    assert started.status_code == 201, started.text
    workspace = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    bind_workspace(sqlite_db, workspace.id)
    policy = decider_from_env().policy(sqlite_db, workspace.id)

    def move():
        sqlite_db.expire_all()
        return asyncio.run(advance_all(sqlite_db, policy, datetime.datetime.now(), lambda: True))

    return move


def test_a_run_goes_on_alone_and_tells_its_end(running, broker, sqlite_db):  # noqa: F811
    broker.results["t-1"] = ("SUCCESS", {})
    assert running() == 1 and len(broker.sent) == 2
    broker.results["t-2"] = ("SUCCESS", {})
    running()
    assert sqlite_db.query(WorkflowRun).one().status == "COMPLETED"
    assert sqlite_db.query(WebhookDelivery).one().payload["event"] == "workflow.run.succeeded"
    assert running() == 0


def test_a_run_stops_when_who_started_it_is_gone(running, acme, broker, sqlite_db):  # noqa: F811
    broker.results["t-1"] = ("SUCCESS", {})
    acme["people"]["alice"][0].is_active = False
    sqlite_db.commit()
    assert running() == 0 and len(broker.sent) == 1


def test_a_run_being_moved_is_left_to_its_mover(running, broker, sqlite_db):  # noqa: F811
    broker.results["t-1"] = ("SUCCESS", {})
    run = sqlite_db.query(WorkflowRun).one()
    broker.locks.keys[f"sld:workflow-run:{run.id}"] = "somebody"
    running()
    assert len(broker.sent) == 1


def test_a_pass_as_the_app_role_keeps_each_tenants_rows(pg, monkeypatch):  # noqa: F811
    """On a real Postgres with RLS: each workspace sends its own deliveries, once."""
    owner, app = pg
    sent = []
    monkeypatch.setattr(delivery, "decrypt", lambda value: value)
    monkeypatch.setattr(
        tick.delivery.deliver_due,
        "__defaults__",
        (lambda _kind, config, _m: sent.append(config["url"]) or 200,),
    )
    for slug in ("one", "two"):
        ws, _ = _seed(owner, slug, enabled=False)
        with owner.begin() as conn:
            hook = conn.execute(
                text(
                    "INSERT INTO webhooks (workspace_id, name, kind, config, secret, topics, enabled,"
                    " created_at) VALUES (:ws, 'h', 'webhook', :u, 's', '[]', true, now()) RETURNING id"
                ),
                {"ws": ws, "u": json.dumps({"url": f"https://{slug}"})},
            ).scalar()
            conn.execute(
                text(
                    "INSERT INTO webhook_deliveries (workspace_id, webhook_id, event_key, payload,"
                    " status, attempts, next_attempt_at, created_at) VALUES"
                    " (:ws, :h, 'k', '{\"event\": \"e\"}', 'pending', 0, :at, :at)"
                ),
                {"ws": ws, "h": hook, "at": utc_now() - datetime.timedelta(minutes=1)},
            )
    sessions = sessionmaker(bind=app)
    totals = tick.run_pass(sessions, decider_from_env())
    assert "failed" not in totals and totals["sent"] == 2
    assert sorted(sent) == ["https://one", "https://two"]
    assert tick.run_pass(sessions, decider_from_env())["sent"] == 0


def test_a_broken_step_does_not_hold_the_deliveries(acme, sqlite_db, sqlite_sessions, monkeypatch):
    hook = {
        "name": "x",
        "destination": {"kind": "webhook", "url": "https://1.1.1.1/"},
        "topics": ["workflow.finished"],
    }
    made = acme["call"]("alice", "POST", "/webhooks", hook).json()
    acme["call"]("alice", "POST", f"/webhooks/{made['id']}/tests")

    def broken(*_args):
        raise RuntimeError("boom")

    monkeypatch.setattr(tick.watcher, "settle", broken)
    monkeypatch.setattr(tick.delivery.deliver_due, "__defaults__", (lambda *_: 200,))
    totals = tick.run_pass(sqlite_sessions, decider_from_env())
    assert totals["failed"] == 1 and totals["sent"] == 1
