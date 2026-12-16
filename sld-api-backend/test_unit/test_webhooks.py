# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Outgoing webhooks: from the queued job to the signed, retried delivery."""

import json
from datetime import timedelta

import pytest
from requests import ConnectTimeout

from src.integrations.infrastructure import safe_http
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.infrastructure.models import WorkspaceRow
from src.tenancy.infrastructure.v1_scope import bind_workspace
from src.webhooks.domain.signature import signature
from src.webhooks.infrastructure import delivery, watcher
from src.webhooks.infrastructure.models import TaskWatch, Webhook, WebhookDelivery
from test_unit.test_run_flows import _post, broker, place  # noqa: F401  fixtures

URL = "https://1.1.1.1/hook?token=s3cret"
TO = {"kind": "webhook", "url": URL}
ALL = ["deployment.started", "deployment.succeeded", "deployment.failed", "drift.detected"]


def always() -> bool:
    return True


@pytest.fixture
def hook(acme):
    made = acme["call"](
        "alice", "POST", "/webhooks", {"name": "chat", "destination": TO, "topics": ALL}
    )
    assert made.status_code == 201, made.text
    return made.json()


@pytest.fixture
def db(acme, sqlite_db):
    bind_workspace(sqlite_db, sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one().id)
    return sqlite_db


def _events(db):
    rows = db.query(WebhookDelivery).order_by(WebhookDelivery.id)
    return [row.payload["event"] for row in rows]


def test_the_secret_and_the_url_are_never_shown_again(acme, hook, db):
    listed = acme["call"]("alice", "GET", "/webhooks").json()["items"]
    assert listed == [{k: v for k, v in hook.items() if k != "secret"}]
    assert (hook["kind"], hook["target"]) == ("webhook", "1.1.1.1") and "s3cret" not in json.dumps(
        listed
    )
    row = db.query(Webhook).one()
    assert "s3cret" not in row.config and hook["secret"] not in row.secret


@pytest.mark.parametrize(
    "url", ["http://1.1.1.1/", "https://127.0.0.1/", "https://169.254.169.254/"]
)
def test_an_internal_or_plain_address_is_refused(acme, url):
    body = {"name": "x", "destination": TO | {"url": url}, "topics": ["drift.detected"]}
    refused = acme["call"]("alice", "POST", "/webhooks", body)
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "UNSAFE_URL"


def test_only_who_manages_integrations_touches_webhooks(acme, hook):
    acme["grant"]("bob", "developer")
    body = {"name": "x", "destination": TO, "topics": ["drift.detected"]}
    assert acme["call"]("bob", "POST", "/webhooks", body).status_code == 403
    assert acme["call"]("bob", "DELETE", f"/webhooks/{hook['id']}").status_code == 403


def test_a_deployment_is_told_when_it_starts_and_ends(acme, hook, db, place, broker):  # noqa: F811
    made = _post(acme, "/deployments", place | {"name": "db"})
    assert made.status_code == 201, made.text
    assert _events(db) == ["deployment.apply.started"]
    assert watcher.settle(db, utc_now(), always) == 0  # still running
    broker.results[db.query(TaskWatch).one().task_id] = ("SUCCESS", {"command": "apply"})
    assert watcher.settle(db, utc_now(), always) == 1
    assert watcher.settle(db, utc_now(), always) == 0
    assert _events(db) == ["deployment.apply.started", "deployment.apply.succeeded"]
    assert db.query(WebhookDelivery).first().payload["deployment"]["name"] == "db"


def test_drift_is_its_own_event_and_a_lost_result_is_let_go(acme, hook, db, place, broker):  # noqa: F811
    _post(acme, "/deployments", place | {"name": "db"})
    watch = db.query(TaskWatch).one()
    broker.results[watch.task_id] = ("SUCCESS", {"drift": True})
    watcher.settle(db, utc_now(), always)
    assert _events(db)[1:] == ["deployment.apply.succeeded", "deployment.drift.detected"]
    db.add(TaskWatch(task_id="lost", event={}, created_at=utc_now() - timedelta(days=3)))
    db.commit()
    assert watcher.settle(db, utc_now(), always) == 0 and db.query(TaskWatch).count() == 0


def test_a_broken_outbox_never_breaks_the_deployment(acme, db, place, broker, monkeypatch):  # noqa: F811
    from src.webhooks.infrastructure import outbox

    def broken(*_args, **_kw):
        raise RuntimeError("boom")

    monkeypatch.setattr(outbox, "publish", broken)
    assert _post(acme, "/deployments", place | {"name": "db"}).status_code == 201


def test_a_delivery_is_signed_and_retried_until_it_gives_up(acme, hook, db):
    call = acme["call"]
    assert call("alice", "POST", f"/webhooks/{hook['id']}/tests").status_code == 202
    sent = []

    def refuse(_kind, config, message):
        sent.append((config["url"], message.body, message.labels))
        return 500

    now = utc_now()
    assert delivery.deliver_due(db, now, always, refuse) == 1
    url, body, headers = sent[0]
    assert url == URL and json.loads(body)["event"] == headers["X-SLD-Event"] == "webhook.test"
    expected = signature(hook["secret"], headers["X-SLD-Timestamp"], body)
    assert headers["X-SLD-Signature"] == expected
    assert delivery.deliver_due(db, now, always, refuse) == 0  # not due yet
    for _ in range(10):
        now += timedelta(hours=9)
        delivery.deliver_due(db, now, always, refuse)
    assert len(sent) == 6
    (told,) = call("alice", "GET", f"/webhooks/{hook['id']}/deliveries").json()["items"]
    assert (told["status"], told["attempts"], told["response_status"]) == ("failed", 6, 500)
    again = call("alice", "POST", f"/webhooks/{hook['id']}/deliveries/{told['id']}/redeliveries")
    assert again.status_code == 202
    assert delivery.deliver_due(db, utc_now(), always, lambda *_: 204) == 1
    newest = call("alice", "GET", f"/webhooks/{hook['id']}/deliveries").json()["items"][0]
    assert newest["status"] == "delivered"


def test_a_dead_receiver_takes_one_try_per_pass_and_leaks_no_url(acme, hook, db):
    for _ in range(3):
        acme["call"]("alice", "POST", f"/webhooks/{hook['id']}/tests")

    def dead(*_args):
        raise ConnectTimeout(f"cannot reach {URL}")

    assert delivery.deliver_due(db, utc_now(), always, dead) == 1
    assert db.query(WebhookDelivery).filter_by(attempts=1).one().error == "ConnectTimeout"
    assert delivery.deliver_due(db, utc_now(), lambda: False, dead) == 0


def test_a_name_that_turns_internal_is_never_called(acme, hook, db, monkeypatch):
    """The address is checked again on every send, not only when it was saved."""
    acme["call"]("alice", "POST", f"/webhooks/{hook['id']}/tests")
    monkeypatch.setattr(
        safe_http.socket, "getaddrinfo", lambda *_a, **_k: [(2, 1, 6, "", ("10.0.0.5", 443))]
    )
    delivery.deliver_due(db, utc_now(), always)
    row = db.query(WebhookDelivery).one()
    assert row.status == "pending" and row.response_status is None and row.error


def test_a_paused_webhook_gets_nothing(acme, hook, db, place, broker):  # noqa: F811
    paused = acme["call"]("alice", "PATCH", f"/webhooks/{hook['id']}", {"enabled": False})
    assert paused.json()["enabled"] is False
    _post(acme, "/deployments", place | {"name": "db"})
    assert _events(db) == []


def test_another_workspace_hears_nothing(acme, hook, db, v2_client):
    """Without row-level security too: here the ORM scope is the only filter."""
    from src.webhooks.infrastructure.outbox import publish

    _, headers = acme["people"]["alice"]
    v2_client.post("/api/v2/workspaces", json={"name": "Other"}, headers=headers)
    other = db.query(WorkspaceRow).filter_by(slug="other").one().id
    bind_workspace(db, other)
    assert publish(db, "drift.detected", "k", {"event": "x"}) == 0
    assert delivery.deliver_due(db, utc_now(), always) == 0
    db.info.clear()
    with pytest.raises(RuntimeError):
        publish(db, "drift.detected", "k", {"event": "x"})


def test_an_unreadable_task_is_skipped(acme, hook, db, place, broker, monkeypatch):  # noqa: F811
    db.add(TaskWatch(task_id="broken", event={}, created_at=utc_now()))
    db.add(TaskWatch(task_id="broken-old", event={}, created_at=utc_now() - timedelta(days=3)))
    db.commit()
    _post(acme, "/deployments", place | {"name": "db"})
    broker.results["t-1"] = ("SUCCESS", {})
    real = watcher.observe_task

    def observe(desk, task_id):
        if task_id.startswith("broken"):
            raise RuntimeError("unreadable result")
        return real(desk, task_id)

    monkeypatch.setattr(watcher, "observe_task", observe)
    assert watcher.settle(db, utc_now(), always) == 1
    assert "deployment.apply.succeeded" in _events(db)
    assert [w.task_id for w in db.query(TaskWatch)] == ["broken"]
