# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A manual run through v2: as the caller, behind the dispatcher's gates."""

from fastapi import HTTPException

from src.scheduler.application.dto import FIELD_OF_KIND, ScheduleRunOut
from src.scheduler.application.schedules import found
from src.scheduler.domain.actions import PERMISSIONS
from src.scheduler.infrastructure import repositories as crud
from src.scheduler.infrastructure.claims import snapshot
from src.scheduler.infrastructure.runner import (
    ScheduleRefused,
    authorize,
    dispatch_action,
    keep_sent_locks,
    release_unsent_locks,
)
from src.scheduler.infrastructure.sql_schedules import find_target
from src.shared_kernel.domain.errors import ConflictError, ForbiddenError, NotFoundError


def _check_caller(db, context, row) -> None:
    """The caller's own permission, API-key cap included, where the target lives."""
    target = find_target(db, FIELD_OF_KIND[row.target_kind], row.target_id or row.deploy_id)
    if target is None:
        raise NotFoundError("the schedule's target is gone")
    permission = PERMISSIONS[row.action]
    if not context.allows(permission, target.project_id, target.environment_id):
        raise ForbiddenError(f"missing permission {permission}", "PERMISSION_DENIED")


# A refusal about the deployment's state, not the caller's rights.
_REFUSALS = {"POWERED_OFF": ConflictError}


def gate_as_caller(db, context, row) -> None:
    """Casbin as the caller and the deploy gates; takes the deploy lock last."""
    try:
        authorize(db, row, context.access.policy, context.principal.user_id)
    except ScheduleRefused as refused:
        code = str(refused).split(":")[0]
        raise _REFUSALS.get(code, ForbiddenError)(str(refused), code) from refused
    except HTTPException as refused:  # protection or the deploy lock
        raise ConflictError(str(refused.detail), "DEPLOYMENT_BUSY") from refused


async def run_schedule_now(db, repo, context, schedule_id: str) -> ScheduleRunOut:
    row = found(repo, schedule_id)
    _check_caller(db, context, row)
    gate_as_caller(db, context, row)
    frozen = snapshot(row)
    try:
        ref = await dispatch_action(db, frozen, context.principal.username)
    except Exception:
        release_unsent_locks(db)
        raise
    keep_sent_locks(db)
    return ScheduleRunOut.of(crud.create_run(db, row.id, frozen, trigger="manual", task_id=ref))
