# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Use cases of /workspaces/{ws}/schedules (v2).

Writing a schedule needs `schedules:write` and also the permission of its action where
the target lives: nobody schedules an apply they could not run themselves. The
dispatcher checks the owner again on every run (bindings change).
"""

from collections.abc import Callable

from src.scheduler.application.cron import (
    InvalidCronError,
    compute_next_fire_at,
    enforce_min_interval,
    validate_cron,
)
from src.scheduler.application.dto import (
    FIELD_OF_KIND,
    TARGET_OF,
    ScheduleCreate,
    ScheduleOut,
    ScheduleRunOut,
    ScheduleUpdate,
)
from src.scheduler.domain.actions import PERMISSIONS
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import (
    ForbiddenError,
    NotFoundError,
    ValidationFailedError,
)
from src.shared_kernel.domain.pagination import Page, PageRequest

FindTarget = Callable[[str, int], object]


def _check_cron(cron: str, timezone: str) -> None:
    try:
        enforce_min_interval(cron)
        validate_cron(cron, timezone)
    except (InvalidCronError, ValueError) as error:
        raise ValidationFailedError(str(error), "INVALID_CRON") from error


def _may_run(context, action: str, target) -> None:
    """schedules:write and the action itself, both where the target lives."""
    for permission in ("schedules:write", PERMISSIONS[action]):
        if not context.allows(permission, target.project_id, target.environment_id):
            raise ForbiddenError(f"missing permission {permission}", "PERMISSION_DENIED")


def found(repo, schedule_id: str):
    row = repo.find(schedule_id)
    if row is None:
        raise NotFoundError("no such schedule")
    return row


def list_schedules(repo, request: PageRequest, deployment_id: int | None) -> PageOut[ScheduleOut]:
    page = Page.of(repo.page(request, deployment_id), request, key_of=lambda r: str(r.id))
    return PageOut[ScheduleOut](
        items=[ScheduleOut.of(r) for r in page.items], next_cursor=page.next_cursor
    )


def create_schedule(repo, context, find_target: FindTarget, data: ScheduleCreate) -> ScheduleOut:
    target = find_target(TARGET_OF[data.action], data.target_id())
    if target is None:
        raise NotFoundError(f"no such target for {data.action}")
    _may_run(context, data.action, target)
    _check_cron(data.cron, data.timezone)
    row = repo.create(
        deploy_id=target.target_id if target.kind == "deploy" else None,
        target_kind=target.kind,
        target_id=target.target_id,
        source="manual",
        squad=target.squad,
        project_id=target.project_id,
        action=data.action,
        cron=data.cron,
        timezone=data.timezone,
        enabled=data.enabled,
        next_run_at=compute_next_fire_at(data.cron, data.timezone, after=utc_now()),
        created_at=utc_now(),
        created_by=context.principal.user_id,
    )
    return ScheduleOut.of(row)


def _changes_what_runs(row, data: ScheduleUpdate) -> bool:
    edits = (data.cron, row.cron), (data.timezone, row.timezone)
    changed = any(new is not None and new != old for new, old in edits)
    return changed or (data.enabled is True and not row.enabled)


def _reown(row, context, find_target: FindTarget) -> None:
    target = find_target(FIELD_OF_KIND[row.target_kind], row.target_id or row.deploy_id)
    if target is None:
        raise NotFoundError("the schedule's target is gone")
    _may_run(context, row.action, target)
    row.created_by = context.principal.user_id


def update_schedule(
    repo, context, find_target: FindTarget, schedule_id: str, data: ScheduleUpdate
) -> ScheduleOut:
    """Whoever changes when it runs, or turns it on, becomes the user it runs as."""
    row = found(repo, schedule_id)
    if _changes_what_runs(row, data):
        _reown(row, context, find_target)
    cron, timezone = data.cron or row.cron, data.timezone or row.timezone or "UTC"
    _check_cron(cron, timezone)
    row.cron, row.timezone = cron, timezone
    row.enabled = row.enabled if data.enabled is None else data.enabled
    row.next_run_at = compute_next_fire_at(cron, timezone, after=utc_now())
    row.updated_at = utc_now()
    repo.save()
    return ScheduleOut.of(row)


def delete_schedule(repo, schedule_id: str) -> None:
    repo.delete(found(repo, schedule_id))


def list_runs(repo, schedule_id: str, request: PageRequest) -> PageOut[ScheduleRunOut]:
    schedule = found(repo, schedule_id)
    page = Page.of(repo.runs(schedule, request), request, key_of=lambda r: str(r.id))
    return PageOut[ScheduleRunOut](
        items=[ScheduleRunOut.of(r) for r in page.items], next_cursor=page.next_cursor
    )
