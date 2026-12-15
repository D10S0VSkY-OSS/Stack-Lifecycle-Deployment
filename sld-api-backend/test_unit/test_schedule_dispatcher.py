# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The Celery-beat schedule dispatcher on a real Postgres, as the non-owner app role.

The action itself is faked (it would reach Redis and Celery); claiming, the unique
occurrence, catch-up, the per-workspace session and the owner's permission are real.
"""

import asyncio
import datetime
import threading
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from src.scheduler.infrastructure import claims, dispatcher, migration, runner
from test_unit.test_rls import pg  # noqa: F401  the owner + app-role engines

T0 = datetime.datetime(2026, 12, 7, 10, 0)  # naive UTC, as stored


class Policy:
    """Casbin stand-in: who may run what (the real matrix has its own tests)."""

    def __init__(self, workspace_id, allowed=True):
        self.workspace_id, self.allowed = workspace_id, allowed

    def allows(self, _user, _scope, permission):
        return self.allowed and permission != "deployments:approve"


class Decider:
    def __init__(self, allowed=True):
        self.allowed = allowed

    def policy(self, _db, workspace_id):
        return Policy(workspace_id, self.allowed)


@pytest.fixture
def sent(monkeypatch):
    calls = []

    async def fake_dispatch(_db, item, username):
        calls.append((item["target_id"], username))
        return f"task-{uuid.uuid4().hex[:8]}"

    monkeypatch.setattr(dispatcher, "dispatch_action", fake_dispatch)
    return calls


def _seed(owner, slug: str, next_run_at=T0 - datetime.timedelta(minutes=1), enabled=True):
    ws = uuid.uuid4()
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO workspaces (id, slug, name, status, created_at)"
                " VALUES (:id, :s, :s, 'active', now())"
            ),
            {"id": ws, "s": slug},
        )
        user = conn.execute(
            text(
                "INSERT INTO users (username, fullname, email, password, is_active, squad, role)"
                " VALUES (:u, :u, :e, 'x', true, '[]', '[]') RETURNING id"
            ),
            {"u": f"owner-{slug}", "e": f"{slug}@example.test"},
        ).scalar()
        policy = conn.execute(
            text(
                "INSERT INTO policies (workspace_id, name, template_key, mode, provider, squad,"
                " enabled) VALUES (:ws, 'gov', 't', 'detect', 'aws', 'team', true) RETURNING id"
            ),
            {"ws": ws},
        ).scalar()
        schedule = conn.execute(
            text(
                "INSERT INTO schedules (workspace_id, target_kind, target_id, source, squad,"
                " action, cron, timezone, enabled, next_run_at, created_by)"
                " VALUES (:ws, 'policy', :p, 'manual', 'team', 'custodian', '* * * * *', 'UTC',"
                " :en, :next, :u) RETURNING id"
            ),
            {"ws": ws, "en": enabled, "next": next_run_at, "u": user, "p": policy},
        ).scalar()
    return ws, schedule


def _runs(owner, schedule_id):
    with owner.connect() as conn:
        return conn.execute(
            text("SELECT due_at, status FROM schedule_runs WHERE schedule_id = :s"),
            {"s": schedule_id},
        ).all()


def _tick(app, ws, decider, now):
    with sessionmaker(bind=app)() as db:
        return asyncio.run(dispatcher.dispatch_workspace(db, ws, decider, now))


def test_two_concurrent_dispatchers_enqueue_a_due_run_once(pg, sent):  # noqa: F811
    owner, app = pg
    ws, schedule = _seed(owner, "a")
    start, results = threading.Barrier(2), []

    def one_dispatcher():
        start.wait()
        results.append(_tick(app, ws, Decider(), T0))

    threads = [threading.Thread(target=one_dispatcher) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sum(r.get("claimed", 0) for r in results) == 1
    assert len(sent) == 1 and len(_runs(owner, schedule)) == 1


def test_the_same_occurrence_cannot_be_claimed_twice(pg):  # noqa: F811
    owner, app = pg
    ws, schedule = _seed(owner, "a")
    sessions = sessionmaker(bind=app)
    with sessions() as first, sessions() as second:
        for db in (first, second):
            dispatcher.bind_workspace(db, ws)
        assert claims.claim(first, schedule, T0) is not None
        with owner.begin() as conn:  # rewind, as a stale reader would see it
            conn.execute(
                text("UPDATE schedules SET next_run_at = :t"),
                {"t": T0 - datetime.timedelta(minutes=1)},
            )
        assert claims.claim(second, schedule, T0) is None  # unique (schedule_id, due_at)
    assert len(_runs(owner, schedule)) == 1


def test_missed_ticks_are_caught_up_once(pg, sent):  # noqa: F811
    owner, app = pg
    ws, schedule = _seed(owner, "a", next_run_at=T0 - datetime.timedelta(hours=3))
    assert _tick(app, ws, Decider(), T0)["claimed"] == 1
    assert _tick(app, ws, Decider(), T0 + datetime.timedelta(seconds=30)).get("claimed", 0) == 0
    with owner.connect() as conn:
        next_run = conn.execute(text("SELECT next_run_at FROM schedules")).scalar()
    assert next_run == T0 + datetime.timedelta(minutes=1)  # the first one after now
    assert [r.due_at for r in _runs(owner, schedule)] == [T0 - datetime.timedelta(hours=3)]
    assert len(sent) == 1


def test_a_disabled_schedule_is_not_run(pg, sent):  # noqa: F811
    owner, app = pg
    ws, schedule = _seed(owner, "a", enabled=False)
    assert _tick(app, ws, Decider(), T0).get("claimed", 0) == 0
    assert sent == [] and _runs(owner, schedule) == []


def test_a_workspace_session_never_reaches_another_workspace(pg, sent):  # noqa: F811
    owner, app = pg
    ws_a, schedule_a = _seed(owner, "a")
    _ws_b, schedule_b = _seed(owner, "b")
    assert _tick(app, ws_a, Decider(), T0)["claimed"] == 1
    assert len(_runs(owner, schedule_a)) == 1 and _runs(owner, schedule_b) == []
    with sessionmaker(bind=app)() as db:  # B's id through A's session: invisible (RLS)
        dispatcher.bind_workspace(db, ws_a)
        assert claims.claim(db, schedule_b, T0) is None


def test_every_active_workspace_is_dispatched_in_its_own_session(pg, sent):  # noqa: F811
    owner, app = pg
    _seed(owner, "a")
    _seed(owner, "b")
    totals = asyncio.run(dispatcher.dispatch_all(sessionmaker(bind=app), Decider(), lambda: T0))
    assert totals["claimed"] == 2 and len(sent) == 2
    assert {username for _target, username in sent} == {"owner-a", "owner-b"}


def test_an_owner_without_the_permission_gets_a_failed_run(pg, sent):  # noqa: F811
    owner, app = pg
    ws, schedule = _seed(owner, "a")
    assert _tick(app, ws, Decider(allowed=False), T0)["refused"] == 1
    assert sent == []
    [(_, status)] = _runs(owner, schedule)
    assert status == "failed"


def test_a_schedule_that_needs_an_owner_waits_and_then_catches_up_once(pg, sent):  # noqa: F811
    owner, app = pg
    ws, schedule = _seed(owner, "a", next_run_at=T0 - datetime.timedelta(hours=2))
    with owner.begin() as conn:
        user = conn.execute(text("SELECT created_by FROM schedules")).scalar()
        conn.execute(text("UPDATE schedules SET created_by = NULL"))
    assert _tick(app, ws, Decider(), T0).get("claimed", 0) == 0
    assert sent == [] and _runs(owner, schedule) == []
    with owner.begin() as conn:  # someone with the right permission took it over
        conn.execute(text("UPDATE schedules SET created_by = :u"), {"u": user})
    assert _tick(app, ws, Decider(), T0)["claimed"] == 1
    assert len(sent) == 1
    assert runner.PERMISSIONS["drift"] == "deployments:plan"


@pytest.mark.parametrize("kind", ["sqlite", "postgres"])
def test_bootstrap_gives_old_schedules_an_owner_and_retires_the_bot(kind):
    from test_unit.legacy_schema import database

    engine = database(kind)
    with engine.begin() as conn:
        for ddl in (
            "CREATE TABLE users (id integer primary key, fullname varchar(100), is_active boolean)",
            "CREATE TABLE workspace_members (id integer primary key, workspace_id varchar(36),"
            " user_id integer, is_owner boolean)",
            "CREATE TABLE role_bindings (id integer primary key, member_id integer)",
            "CREATE TABLE deployments (id integer primary key, workspace_id varchar(36),"
            " user_id integer)",
            "CREATE TABLE schedules (id integer primary key, workspace_id varchar(36),"
            " deploy_id integer, last_status varchar(200))",
            "CREATE TABLE schedule_runs (id integer primary key, schedule_id integer)",
            "INSERT INTO users VALUES (1, 'Ana', true), (2, :bot, true), (3, 'Bo', true)",
            "INSERT INTO workspace_members VALUES (1, 'w', 1, true), (2, 'w', 2, true)",
            "INSERT INTO role_bindings VALUES (1, 2)",
            "INSERT INTO deployments VALUES (5, 'w', 3), (6, 'w', 9)",
            "INSERT INTO schedules VALUES (1, 'w', 5, NULL), (2, 'w', NULL, NULL), (3, 'w', 6, NULL)",
        ):
            conn.execute(text(ddl), {"bot": migration.BOT_FULLNAME})
        for _ in range(2):  # a second start changes nothing
            migration.add_schedule_owner_and_due(conn)
            migration.retire_schedule_bot(conn)
        owners = conn.execute(text("SELECT id, created_by FROM schedules ORDER BY id")).all()
        waiting = conn.execute(
            text("SELECT count(*) FROM schedules WHERE last_status = 'needs_owner'")
        ).scalar()
        bot = conn.execute(text("SELECT is_active FROM users WHERE id = 2")).scalar()
        members = conn.execute(text("SELECT user_id FROM workspace_members")).scalars().all()
    assert [tuple(row) for row in owners] == [(1, 3), (2, None), (3, None)]  # user 9 is gone
    assert waiting == 2 and not bot and members == [1]
    engine.dispose()
