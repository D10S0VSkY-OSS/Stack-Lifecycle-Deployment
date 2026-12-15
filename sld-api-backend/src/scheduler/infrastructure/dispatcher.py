# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The schedule dispatcher: one pass over every active workspace (decision 4).

`workspaces` has no row-level security, so the app role lists them; each workspace is
then handled in its own session bound to it (v1 scope + RLS). No owner DSN is used.
A workspace whose access policy cannot load is skipped this tick: nothing is claimed,
so its due runs are caught up (once) on the next tick.
"""

import datetime
import logging
import uuid
from collections import Counter
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.deploy.infrastructure import power_states
from src.scheduler.infrastructure import claims
from src.scheduler.infrastructure.models import Schedule, ScheduleRun
from src.scheduler.infrastructure.repositories import sweep_runs
from src.scheduler.infrastructure.runner import (
    authorize,
    dispatch_action,
    keep_sent_locks,
    refusal_of,
    release_unsent_locks,
)
from src.shared.helpers.task_result import task_result
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.domain.workspace import ACTIVE
from src.tenancy.infrastructure.models import WorkspaceRow
from src.tenancy.infrastructure.v1_scope import bind_workspace

log = logging.getLogger(__name__)

BATCH = 200  # due schedules per workspace and tick; the next tick takes the rest


def active_workspaces(session_factory: Callable[[], Session]) -> list[uuid.UUID]:
    with session_factory() as db:
        return list(
            db.execute(select(WorkspaceRow.id).where(WorkspaceRow.status == ACTIVE)).scalars()
        )


def _record(db: Session, claim: claims.Claim, ref: str | None, error: str | None, now) -> None:
    run, schedule = db.get(ScheduleRun, claim.run_id), db.get(Schedule, claim.schedule_id)
    run.task_id = ref[:155] if ref else None
    if error:
        run.status, run.detail, run.resolved_at = "failed", error, now
    schedule.last_status = (f"error: {error}" if error else f"queued:{ref[:12]}")[:200]
    db.commit()


async def _execute(db: Session, claim: claims.Claim, policy, now) -> bool:
    schedule = db.get(Schedule, claim.schedule_id)
    run = db.get(ScheduleRun, claim.run_id)
    try:
        owner = authorize(db, schedule, policy)
        ref = await dispatch_action(db, run.snapshot, owner.username)
    except Exception as error:  # every refusal or enqueue error lands on the run
        db.rollback()
        release_unsent_locks(db)
        _record(db, claim, None, refusal_of(error), now)
        return False
    keep_sent_locks(db)
    _record(db, claim, ref, None, now)
    return True


async def dispatch_workspace(db: Session, workspace_id, decider, now) -> Counter:
    """Claim and run every due schedule of one workspace; the session is bound to it."""
    tally = Counter()
    bind_workspace(db, workspace_id)
    policy = decider.policy(db, workspace_id)  # unavailable: raise before claiming
    tally["healed"] += claims.heal_missing_next_run(db, now)
    for schedule_id in claims.due_schedule_ids(db, now, BATCH):
        claim = claims.claim(db, schedule_id, now)
        if claim is None:
            continue
        tally["claimed"] += 1
        tally["executed" if await _execute(db, claim, policy, now) else "refused"] += 1
    tally["swept"] += sweep_runs(db, now)
    tally["power_learned"] += power_states.settle_pending(db, task_result)
    return tally


async def dispatch_all(
    session_factory: Callable[[], Session],
    decider,
    clock: Callable[[], datetime.datetime] = utc_now,
) -> dict:
    totals = Counter()
    for workspace_id in active_workspaces(session_factory):
        with session_factory() as db:
            try:
                totals += await dispatch_workspace(db, workspace_id, decider, clock())
            except Exception:  # one broken workspace never stops the others
                log.exception("schedules: workspace %s skipped this tick", workspace_id)
                totals["skipped"] += 1
    return dict(totals)
