# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import bindparam, inspect, text
from sqlalchemy.orm import Session

from src.scheduler.application.cron import compute_next_fire_at, validate_cron
from src.scheduler.infrastructure import models
from src.shared.helpers.task_result import task_result
from src.shared_kernel.domain.clock import utc_now


def next_from_cron(cron: str, base: datetime.datetime, timezone: str = "UTC") -> datetime.datetime:
    """Next fire time strictly after `base`, evaluando el cron en su zona IANA
    modelo de runs programados y devolviendo UTC naive."""
    return compute_next_fire_at(cron, timezone or "UTC", after=base)


def create_schedule(
    db: Session,
    squad: str,
    action: str,
    cron: str,
    target_kind: str = "deploy",
    target_id: int | None = None,
    deploy_id: int | None = None,
    source: str = "manual",
    enabled: bool = True,
    timezone: str = "UTC",
    created_by: int | None = None,
) -> models.Schedule:
    # Guard against overly frequent recurring schedules (min 180 min) so the
    # platform isn't saturated by, e.g., a policy set to run every few minutes.
    from src.scheduler.application.cron import enforce_min_interval

    enforce_min_interval(cron)
    validate_cron(cron, timezone or "UTC")
    now = utc_now()
    row = models.Schedule(
        deploy_id=deploy_id
        if deploy_id is not None
        else (target_id if target_kind == "deploy" else None),
        target_kind=target_kind,
        target_id=target_id,
        source=source,
        squad=squad,
        action=action,
        cron=cron,
        timezone=timezone or "UTC",
        enabled=enabled,
        next_run_at=next_from_cron(cron, now, timezone),
        created_at=now,
        created_by=created_by,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def upsert_legacy(
    db: Session, deploy_id: int, action: str, cron: str, squad: str, owner_id: int
) -> None:
    """Sync a deployment's start/destroy cron into a v2 schedule (source=legacy)
    during the APScheduler->v2 cutover. Empty cron removes the legacy schedule;
    a changed cron updates it; otherwise creates it. Only ever touches
    source='legacy' rows, so user-created schedules are never clobbered."""
    existing = (
        db.query(models.Schedule)
        .filter(
            models.Schedule.deploy_id == deploy_id,
            models.Schedule.action == action,
            models.Schedule.source == "legacy",
        )
        .first()
    )
    cron = (cron or "").strip()
    if not cron:
        if existing:
            db.delete(existing)
            db.commit()
        return
    if existing:
        if existing.cron != cron:
            existing.cron = cron
            existing.created_by = owner_id  # runs as whoever set this time
            existing.next_run_at = next_from_cron(cron, utc_now())
            existing.enabled = True
            existing.updated_at = utc_now()
            db.commit()
        return
    create_schedule(
        db,
        squad=squad,
        action=action,
        cron=cron,
        target_kind="deploy",
        target_id=deploy_id,
        deploy_id=deploy_id,
        source="legacy",
        created_by=owner_id,
    )


def list_schedules(
    db: Session, squad: list[str] | None = None, deploy_id: int | None = None
) -> list[models.Schedule]:
    q = db.query(models.Schedule)
    if deploy_id is not None:
        q = q.filter(models.Schedule.deploy_id == deploy_id)
    if squad is not None:  # [] is no squad: nothing, never every one
        q = q.filter(models.Schedule.squad.in_(squad))
    return q.order_by(models.Schedule.next_run_at).all()


def delete_by_deploy_id(db: Session, deploy_id: int) -> int:
    deleted = db.query(models.Schedule).filter(models.Schedule.deploy_id == deploy_id).delete()
    db.commit()
    return int(deleted)


def sync_deploy_schedules(db: Session, deploy_id: int, actor_id: int) -> None:
    """Mirror a deployment's start_time/destroy_time into v2 'legacy' schedules
    (apply/destroy). Invalid/empty crons remove the corresponding schedule. This
    is the APScheduler->v2 cutover: v2 becomes the executor of deploy schedules.
    Best-effort — never raises into the caller."""
    try:
        from croniter import croniter

        from src.deploy.infrastructure import models as deploy_models

        d = db.query(deploy_models.Deploy).filter(deploy_models.Deploy.id == deploy_id).first()
        if d is None:
            return
        for action, cron in (("apply", d.start_time), ("destroy", d.destroy_time)):
            cron = (cron or "").strip()
            valid = bool(cron) and croniter.is_valid(cron)
            upsert_legacy(db, deploy_id, action, cron if valid else "", d.squad, actor_id)
    except Exception:
        db.rollback()


def create_run(
    db: Session,
    schedule_id: int,
    snapshot: dict,
    trigger: str = "schedule",
    task_id: str | None = None,
    status: str = "queued",
    detail: str | None = None,
) -> models.ScheduleRun:
    run = models.ScheduleRun(
        schedule_id=schedule_id,
        trigger=trigger,
        status=status,
        task_id=str(task_id)[:155] if task_id else None,
        snapshot=snapshot,
        detail=detail[:200] if detail else None,
        created_at=utc_now(),
        resolved_at=utc_now() if status != "queued" else None,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


# Celery result state -> the run's final status.
_FINAL = {"SUCCESS": "succeeded", "FAILURE": "failed", "REVOKED": "failed"}
_DETAIL = {
    ("FAILURE", "failed"): "FAILURE",
    ("REVOKED", "failed"): "REVOKED",
    ("SUCCESS", "failed"): "POWER_FAILED: no resource changed",
    ("SUCCESS", "partial"): "POWER_PARTIAL: some resources failed",
}


def _task_states(db: Session, task_ids: list[str]) -> dict[str, str]:
    """States from the result backend; none while no worker has created its table."""
    if not task_ids or not inspect(db.get_bind()).has_table("celery_taskmeta"):
        return {}
    rows = db.execute(
        text("SELECT task_id, status FROM celery_taskmeta WHERE task_id IN :ids").bindparams(
            bindparam("ids", expanding=True)
        ),
        {"ids": task_ids},
    )
    return dict(rows.all())


def _final_of(state: str | None, read_task, task_id: str | None) -> str | None:
    """The run's status from its task: a power job that returns with failed resources
    is `partial` when some resources changed, else `failed` (the task itself succeeds,
    since a power job never raises once something changed)."""
    final = _FINAL.get(state)
    if final != "succeeded":
        return final
    result = read_task(task_id).result
    power = result.get("power") if isinstance(result, dict) else None
    if not isinstance(power, dict) or not result.get("rc"):
        return final
    return "partial" if power.get("status") == "partial" else "failed"


def sweep_runs(
    db: Session, now: datetime.datetime, ttl_minutes: int = 120, read_task=task_result
) -> int:
    """Resolve queued runs from their task's state; past the TTL they time out."""
    pending = (
        db.query(models.ScheduleRun)
        .filter(models.ScheduleRun.status == "queued")
        .order_by(models.ScheduleRun.created_at)
        .limit(500)
        .all()
    )
    states = _task_states(db, [run.task_id for run in pending if run.task_id])
    expired = now - datetime.timedelta(minutes=ttl_minutes)
    resolved = 0
    for run in pending:
        state = states.get(run.task_id)
        final = _final_of(state, read_task, run.task_id)
        final = final or ("timed_out" if run.created_at < expired else None)
        if final:
            run.status, run.resolved_at, resolved = final, now, resolved + 1
            run.detail = run.detail or _DETAIL.get((state, final))
    db.commit()
    return resolved
