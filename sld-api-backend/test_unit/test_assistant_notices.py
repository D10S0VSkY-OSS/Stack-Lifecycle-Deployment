# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Notice drivers over SLD data, the idempotent sync, and per-user / per-squad scoping."""

import datetime as dt

import pytest

from src.assistant.application import notices
from src.assistant.domain import drivers
from src.assistant.domain.facts import Baseline, DeploymentRun, PolicyResult, StackCost
from src.assistant.domain.notices import (
    MemberState,
    NoticeFilter,
    NoticeKind,
    NoticeStatus,
    Reader,
)
from src.assistant.infrastructure.sql_facts import SqlCostBaselines, SqlSldFacts
from src.assistant.infrastructure.sql_notices import SqlNotices
from src.deploy.infrastructure.models import Deploy
from src.policies.infrastructure.models import Policy, PolicyRun
from src.scheduler.infrastructure.models import Schedule, ScheduleRun
from src.tasks.infrastructure.models import CeleryTaskMeta, Tasks

NOW = dt.datetime(2026, 12, 1, 12, 0)
RED, BLUE = Reader(1, frozenset({"red"})), Reader(2, frozenset({"blue"}))
ADMIN = Reader(3, None)


def _deploy(db, id_, squad, drift=None, cost=None):
    db.add(
        Deploy(
            id=id_,
            name=f"d{id_}",
            squad=squad,
            username="u",
            stack_name="vpc",
            environment="prod",
            drift=drift,
            cost=cost,
            created_at=NOW,
        )
    )


def _task(db, deploy_id, task_id, status, minute):
    db.add(
        Tasks(
            task_id=task_id,
            deploy_id=deploy_id,
            username="u",
            squad="red",
            action="Apply",
            created_at=NOW + dt.timedelta(minutes=minute),
        )
    )
    db.add(CeleryTaskMeta(task_id=task_id, status=status))


@pytest.fixture
def seeded(v1_db):
    db = v1_db
    _deploy(db, 1, "red", drift=True, cost={"monthly": 10})
    _deploy(db, 2, "blue", cost={"monthly": 5})
    _task(db, 1, "t1", "SUCCESS", 0)
    _task(db, 1, "t2", "FAILURE", 5)  # the latest run of deployment 1 failed
    _task(db, 2, "t3", "FAILURE", 0)
    _task(db, 2, "t4", "SUCCESS", 5)  # deployment 2 recovered
    db.add(Policy(id=1, name="tags", template_key="k", squad="blue", enabled=True))
    db.add(PolicyRun(id=1, policy_id=1, status="SUCCESS", matched_count=3, acted_count=0))
    db.add(Schedule(id=1, squad="red", action="apply", cron="* * * * *", target_id=1))
    db.add(ScheduleRun(id=1, schedule_id=1, status="timed_out", snapshot={}))
    db.commit()
    return db


def _refresh(db, now=NOW):
    notices.refresh(SqlSldFacts(db), SqlCostBaselines(db), SqlNotices(db), now)


def _kinds(db, reader, where=NoticeFilter(status=NoticeStatus.OPEN)):
    page = notices.list_notices(SqlNotices(db), reader, where, None, 50)
    return sorted(n.notice.kind.value for n in page.items)


def test_drivers_find_each_kind_from_sld_data(seeded):
    _refresh(seeded)
    assert _kinds(seeded, ADMIN) == [
        "drift_detected",
        "failed_deployment",
        "policy_violation",
        "schedule_run_failed",
    ]


def test_sync_is_idempotent_and_scoped_per_squad(seeded):
    _refresh(seeded)
    _refresh(seeded)
    assert _kinds(seeded, RED) == ["drift_detected", "failed_deployment", "schedule_run_failed"]
    assert _kinds(seeded, BLUE) == ["policy_violation"]
    assert _kinds(seeded, Reader(4, frozenset())) == []


def test_state_is_per_user_and_other_squads_are_404(seeded):
    _refresh(seeded)
    store = SqlNotices(seeded)
    first = notices.list_notices(store, RED, NoticeFilter(), None, 50).items[0].notice
    assert notices.count_unread(store, RED) == 3
    notices.set_notice_state(store, RED, first.id, MemberState.DISMISSED, NOW)
    assert notices.count_unread(store, RED) == 2
    assert first.id not in [n.notice.id for n in store.page(RED, NoticeFilter(), None, 50).items]
    assert notices.get_notice(store, ADMIN, first.id).state is MemberState.UNREAD
    with pytest.raises(LookupError):
        notices.set_notice_state(store, BLUE, first.id, MemberState.READ, NOW)


def test_gone_causes_resolve_and_come_back_unread(seeded):
    _refresh(seeded)
    store = SqlNotices(seeded)
    drift = store.page(RED, NoticeFilter(kind=NoticeKind.DRIFT_DETECTED), None, 5).items[0]
    store.set_state(drift.notice.id, 1, MemberState.READ, NOW)
    seeded.query(Deploy).filter(Deploy.id == 1).update({Deploy.drift: False})
    seeded.commit()
    _refresh(seeded)
    assert store.get(RED, drift.notice.id).notice.status.value == "resolved"
    seeded.query(Deploy).filter(Deploy.id == 1).update({Deploy.drift: True})
    seeded.commit()
    _refresh(seeded)
    back = store.get(RED, drift.notice.id)
    assert back.notice.status.value == "open" and back.state is MemberState.UNREAD


def test_paging_with_cursor(seeded):
    _refresh(seeded)
    store = SqlNotices(seeded)
    first = store.page(ADMIN, NoticeFilter(), None, 3)
    rest = store.page(ADMIN, NoticeFilter(), first.next_cursor, 3)
    assert len(first.items) == 3 and len(rest.items) == 1 and rest.next_cursor is None


def test_cost_spike_needs_a_baseline_and_rolls_it_weekly(seeded):
    _refresh(seeded)  # first sight: baselines only
    assert "cost_spike" not in _kinds(seeded, ADMIN)
    seeded.query(Deploy).filter(Deploy.id == 1).update({Deploy.cost: {"monthly": 40}})
    seeded.commit()
    _refresh(seeded, NOW + dt.timedelta(days=1))
    assert "cost_spike" in _kinds(seeded, RED)
    _refresh(seeded, NOW + dt.timedelta(days=8))  # baseline rolled to the new level
    _refresh(seeded, NOW + dt.timedelta(days=9))
    assert "cost_spike" not in _kinds(seeded, RED)


def test_pure_drivers():
    run = DeploymentRun(1, "d", "red", "vpc", "prod", "Apply", "t", "SUCCESS")
    assert drivers.failed_deployment(run) is None
    assert drivers.policy_violation(PolicyResult(1, "p", "red", "detect", 1, "OK", 0, 0)) is None
    small = StackCost("red", "vpc", 12.0)
    assert drivers.cost_spike(small, Baseline(10.0, NOW)) is None  # under the minimum delta
    assert drivers.cost_spike(StackCost("red", "vpc", 30.0), Baseline(10.0, NOW)) is not None


def test_refresh_is_throttled(monkeypatch):
    calls = []
    monkeypatch.setattr(notices, "_last_refresh", float("-inf"))
    monkeypatch.setattr(notices.time, "monotonic", lambda: 5.0)  # a host that just booted
    notices.refresh_if_due(lambda: calls.append(1))
    notices.refresh_if_due(lambda: calls.append(1))
    assert calls == [1]
