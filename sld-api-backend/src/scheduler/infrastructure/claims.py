# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Claiming one due occurrence of a schedule, exactly once (decision 4).

The occurrence is the stored `next_run_at`, never the clock: every dispatcher that
looks at the same schedule names the same `due_at`. A Postgres advisory lock per
schedule serialises dispatchers; the unique `(schedule_id, due_at)` index makes a
second claim of the same occurrence impossible even without it. Claiming moves
`next_run_at` past now in the same transaction: however many ticks were missed,
one run is created (catch up once, no storm).
"""

import datetime
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.scheduler.application.cron import compute_next_fire_at
from src.scheduler.infrastructure.models import Schedule, ScheduleRun

LOCK_CLASS = 0x534C4453  # "SLDS": two-key advisory locks, apart from the bootstrap's
_TRY_LOCK = text("SELECT pg_try_advisory_xact_lock(:cls, :id)")


@dataclass(frozen=True)
class Claim:
    run_id: int
    schedule_id: int
    due_at: datetime.datetime


def due_schedule_ids(db: Session, now: datetime.datetime, limit: int) -> list[int]:
    rows = db.execute(
        select(Schedule.id)
        .where(
            Schedule.enabled.is_(True),
            Schedule.next_run_at <= now,
            Schedule.created_by.is_not(None),  # needs_owner: waits, then catches up once
        )
        .order_by(Schedule.next_run_at)
        .limit(limit)
    )
    ids = list(rows.scalars())
    db.rollback()  # end the read transaction; each claim opens its own
    return ids


def _locked(db: Session, schedule_id: int) -> bool:
    if db.get_bind().dialect.name != "postgresql":
        return True  # SQLite (unit tests): one writer; the unique index still holds
    return bool(db.execute(_TRY_LOCK, {"cls": LOCK_CLASS, "id": schedule_id}).scalar())


def snapshot(row: Schedule) -> dict:
    """The definition frozen on the run when it is claimed."""
    return {
        "action": row.action,
        "target_kind": row.target_kind,
        "target_id": row.target_id if row.target_id is not None else row.deploy_id,
        "deploy_id": row.deploy_id,
        "squad": row.squad,
        "cron": row.cron,
        "timezone": row.timezone or "UTC",
        "source": row.source,
    }


def _advance(row: Schedule, now: datetime.datetime) -> None:
    row.last_run_at = now
    try:
        row.next_run_at = compute_next_fire_at(row.cron, row.timezone or "UTC", after=now)
    except ValueError, KeyError:  # a broken cron or zone must not wedge the dispatcher
        row.enabled, row.last_status = False, "disabled: invalid cron"


def _insert_run(db: Session, row: Schedule, due_at: datetime.datetime, now) -> ScheduleRun | None:
    run = ScheduleRun(
        workspace_id=row.workspace_id,
        schedule_id=row.id,
        trigger="schedule",
        status="queued",
        snapshot=snapshot(row),
        due_at=due_at,
        created_at=now,
    )
    try:
        with db.begin_nested():
            db.add(run)
    except IntegrityError:
        return None  # another dispatcher already holds this occurrence
    return run


def claim(db: Session, schedule_id: int, now: datetime.datetime) -> Claim | None:
    """One transaction: lock, re-read, record the run, advance. None = nothing to do."""
    try:
        if not _locked(db, schedule_id):
            return None  # another dispatcher is on it right now
        row = db.get(Schedule, schedule_id, populate_existing=True)
        if row is None or not row.enabled or row.next_run_at is None or row.next_run_at > now:
            return None
        due_at = row.next_run_at
        run = _insert_run(db, row, due_at, now)
        _advance(row, now)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return Claim(run.id, schedule_id, due_at) if run else None


def heal_missing_next_run(db: Session, now: datetime.datetime) -> int:
    """Enabled rows without a next run get one; a broken cron disables the row."""
    rows = (
        db.execute(
            select(Schedule).where(Schedule.enabled.is_(True), Schedule.next_run_at.is_(None))
        )
        .scalars()
        .all()
    )
    for row in rows:
        try:
            row.next_run_at = compute_next_fire_at(row.cron, row.timezone or "UTC", after=now)
        except ValueError, KeyError:
            row.enabled, row.last_status = False, "disabled: invalid cron/timezone"
    db.commit()
    return len(rows)
