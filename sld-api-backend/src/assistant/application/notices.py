# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Use cases of the assistant inbox: refresh from SLD data, list, open, mark, count."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from datetime import datetime

from src.assistant.domain import drivers
from src.assistant.domain.facts import CostBaselines, SldFacts
from src.assistant.domain.notices import (
    Candidate,
    MemberNotice,
    MemberState,
    NoticeFilter,
    NoticeKind,
    NoticePage,
    NoticeStore,
    Reader,
)

log = logging.getLogger(__name__)
REFRESH_SECONDS = 60
# shortcut: per-process throttle; several replicas each refresh once a minute, which the
# idempotent sync tolerates. Move to the scheduler if refreshes ever get expensive.
_refresh_lock = threading.Lock()
_last_refresh = float("-inf")  # monotonic time starts near 0 on a fresh host

DRIVERS: dict[NoticeKind, Callable[[SldFacts], list[Candidate]]] = {
    NoticeKind.FAILED_DEPLOYMENT: lambda f: drivers.found(
        f.latest_runs(), drivers.failed_deployment
    ),
    NoticeKind.DRIFT_DETECTED: lambda f: drivers.found(f.drifted(), drivers.drift_detected),
    NoticeKind.POLICY_VIOLATION: lambda f: drivers.found(
        f.policy_results(), drivers.policy_violation
    ),
    NoticeKind.SCHEDULE_RUN_FAILED: lambda f: drivers.found(
        f.schedule_results(), drivers.schedule_run_failed
    ),
}


def cost_spikes(facts: SldFacts, baselines: CostBaselines, now: datetime) -> list[Candidate]:
    """Spikes against each stack's baseline; stale or missing baselines are rolled."""
    known = baselines.all()
    spikes = []
    for cost in facts.stack_costs():
        baseline = known.get((cost.squad, cost.stack))
        spike = drivers.cost_spike(cost, baseline)
        if spike is not None:
            spikes.append(spike)
        if drivers.stale(baseline, now):
            baselines.put(cost.squad, cost.stack, cost.monthly, now)
    return spikes


def refresh(facts: SldFacts, baselines: CostBaselines, store: NoticeStore, now: datetime) -> None:
    """Run every driver and sync its kind. A failing driver leaves its notices as they were."""
    found = {kind: lambda f=detect: f(facts) for kind, detect in DRIVERS.items()}
    found[NoticeKind.COST_SPIKE] = lambda: cost_spikes(facts, baselines, now)
    for kind, detect in found.items():
        try:
            store.sync(kind, detect(), now)
        except Exception:
            log.exception("notice driver %s failed", kind)


def refresh_if_due(run: Callable[[], None]) -> None:
    """At most one refresh per REFRESH_SECONDS in this process; readers never wait on one."""
    global _last_refresh
    if time.monotonic() - _last_refresh < REFRESH_SECONDS or not _refresh_lock.acquire(False):
        return
    try:
        _last_refresh = time.monotonic()
        run()
    finally:
        _refresh_lock.release()


def list_notices(
    store: NoticeStore, reader: Reader, where: NoticeFilter, cursor: str | None, limit: int
) -> NoticePage:
    return store.page(reader, where, cursor, limit)


def get_notice(store: NoticeStore, reader: Reader, notice_id: str) -> MemberNotice:
    found = store.get(reader, notice_id)
    if found is None:
        raise LookupError("notice not found")
    return found


def set_notice_state(
    store: NoticeStore, reader: Reader, notice_id: str, state: MemberState, now: datetime
) -> MemberNotice:
    """Only for the user asking; a notice outside their squads is a 404, never a write."""
    get_notice(store, reader, notice_id)
    store.set_state(notice_id, reader.user_id, state, now)
    return get_notice(store, reader, notice_id)


def count_unread(store: NoticeStore, reader: Reader) -> int:
    return store.unread(reader)
