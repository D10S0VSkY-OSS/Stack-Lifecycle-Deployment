# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Run a claimed occurrence as the schedule's owner, inside its workspace.

The session is bound to the workspace (v1 scope + RLS). The owner must still be an
active user whose bindings grant the action where the target lives (Casbin); deploy
actions then pass the same gates a person's request does: protection, approval, the
deploy lock, and OPA admission on the way to the queue (`_send_job`). A refusal is
recorded on the run, never retried.
"""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.deploy.application.scheduled_actions import run_scheduled_action
from src.deploy.domain.power import POWERED_DOWN
from src.identity.domain.scope import request_scope
from src.scheduler.domain.actions import GUARDED, PERMISSIONS, SCAN_KINDS, fits_target
from src.scheduler.infrastructure.models import Schedule
from src.shared.helpers.get_data import (
    HELD_LOCKS,
    RELEASE_IF_OWNER,
    check_deploy_task_pending_state,
    check_not_protected,
    deploy,
)
from src.shared_kernel.domain.errors import ValidationFailedError
from src.users.infrastructure.models import User


class ScheduleRefused(Exception):
    """The run may not happen; the message is recorded on it."""


def _active(db: Session, user_id: int | None) -> User:
    user = db.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise ScheduleRefused("NO_OWNER: the schedule's owner is gone or disabled")
    return user


def _deployment(db: Session, schedule: Schedule):
    found = deploy(db, deploy_id=schedule.target_id or schedule.deploy_id)
    if found is None:
        raise ScheduleRefused("NOT_FOUND: the deployment is gone")
    return found


def _deployment_scope(db: Session, schedule: Schedule, workspace_id) -> str:
    target = _deployment(db, schedule)
    return request_scope(workspace_id, target.project_id, target.environment_id)


def _policy(db: Session, schedule: Schedule):
    from src.policies.infrastructure import repositories as policies

    target = policies.get_policy(db, schedule.target_id)
    if target is None:
        raise ScheduleRefused("NOT_FOUND: the policy is gone")
    return target


def _policy_scope(db: Session, schedule: Schedule, workspace_id) -> str:
    return request_scope(workspace_id, _policy(db, schedule).project_id)


def _check_enforce(db: Session, schedule: Schedule, policy, user: User) -> None:
    """An enforcing policy also needs its template's enforce permission, as run by hand."""
    from src.policies.application.governance import enforce_permission
    from src.policies.application.templates import get_template

    target = _policy(db, schedule)
    if target.mode != "enforce":
        return
    try:
        permission = enforce_permission(get_template(target.template_key) or {})
    except ValidationFailedError:
        raise ScheduleRefused("PERMISSION_DENIED: the template cannot enforce") from None
    if not policy.allows(
        user.id, request_scope(policy.workspace_id, target.project_id), permission
    ):
        raise ScheduleRefused(f"PERMISSION_DENIED: {permission} is not granted")


def _account_scope(_db: Session, _schedule: Schedule, workspace_id) -> str:
    """An account serves the whole workspace: only workspace-wide bindings scan it."""
    return request_scope(workspace_id)


# Where the permission is asked: always the target itself, never the schedule's copy.
_SCOPES = {
    "deploy": _deployment_scope,
    "policy": _policy_scope,
    **dict.fromkeys(SCAN_KINDS.values(), _account_scope),
}


def _scope(db: Session, schedule: Schedule, workspace_id) -> str:
    return _SCOPES[schedule.target_kind](db, schedule, workspace_id)


def _check_deploy_gates(db: Session, schedule: Schedule, can_approve: bool) -> None:
    target = _deployment(db, schedule)
    if schedule.action in GUARDED:
        check_not_protected(target)
    if schedule.action == "drift" and target.power_status in POWERED_DOWN:
        raise ScheduleRefused("POWERED_OFF: no drift check while the deployment is off")
    awaiting = target.requires_approval and not target.approved
    if schedule.action == "apply" and awaiting and not can_approve:
        raise ScheduleRefused("APPROVAL_REQUIRED: the deployment awaits approval")
    check_deploy_task_pending_state(db, target.state_key, target.task_id)


def check_permission(db: Session, schedule: Schedule, policy, user_id: int | None) -> User:
    """The user, if active and their bindings grant the action where the target lives."""
    user = _active(db, user_id)
    if not fits_target(schedule.target_kind, schedule.action):
        raise ScheduleRefused(f"UNSUPPORTED: {schedule.action!r} on a {schedule.target_kind}")
    permission = PERMISSIONS[schedule.action]
    if not policy.allows(user.id, _scope(db, schedule, policy.workspace_id), permission):
        raise ScheduleRefused(f"PERMISSION_DENIED: {permission} is not granted")
    if schedule.target_kind == "policy":
        _check_enforce(db, schedule, policy, user)
    return user


def authorize(db: Session, schedule: Schedule, policy, user_id: int | None = None) -> User:
    """Who runs it (the owner unless told), once Casbin and the deploy gates agree.
    Takes the deploy lock last; release_unsent_locks undoes it if the send fails."""
    user = check_permission(db, schedule, policy, user_id or schedule.created_by)
    if schedule.target_kind == "deploy":
        scope = _scope(db, schedule, policy.workspace_id)
        can_approve = policy.allows(user.id, scope, "deployments:approve")
        _check_deploy_gates(db, schedule, can_approve)
    return user


def release_unsent_locks(db: Session) -> None:
    """A refused or failed send leaves no job to release the deploy lock it took."""
    from src.shared.helpers.get_data import r

    for key, token in db.info.pop(HELD_LOCKS, {}).items():
        r.eval(RELEASE_IF_OWNER, 1, key, token)


def keep_sent_locks(db: Session) -> None:
    """The job owns the lock now; the worker releases it."""
    db.info.pop(HELD_LOCKS, None)


def _run_policy(db: Session, target: int, _action: str, username: str):
    from src.policies.application.run import run_policy_now
    from src.policies.infrastructure.policy_runner import PolicyRunner

    return run_policy_now(PolicyRunner(db), policy_id=target, username=username)


def _scan_of(provider: str):
    def run(db: Session, target: int, _action: str, username: str):
        from src.scans.application.run import run_account_scan_now
        from src.scans.infrastructure.scan_desk import WorkerScanDesk

        return run_account_scan_now(WorkerScanDesk(db), provider, target, username)

    return run


async def _run_deploy(db: Session, target: int, action: str, username: str):
    from src.deploy.infrastructure.job_desk import SqlJobDesk

    return await run_scheduled_action(
        SqlJobDesk(db), deploy_id=target, action=action, username=username
    )


_RUNNERS = {
    "deploy": _run_deploy,
    "policy": _run_policy,
    **{kind: _scan_of(provider) for provider, kind in SCAN_KINDS.items()},
}


async def dispatch_action(db: Session, item: dict, username: str) -> str:
    """Enqueue the action on its target; the target's kind picks the path."""
    kind, action = item.get("target_kind") or "deploy", (item.get("action") or "").lower()
    if not fits_target(kind, action):
        raise ScheduleRefused(f"UNSUPPORTED: {action!r} on a {kind}")
    target = item.get("target_id") or item.get("deploy_id")
    ref = _RUNNERS[kind](db, target, action, username)
    return str(await ref if kind == "deploy" else ref)


def refusal_of(error: Exception) -> str:
    """One line for the run's detail; HTTP errors from the shared gates keep their text."""
    if isinstance(error, HTTPException):
        return f"{error.status_code}: {error.detail}"[:200]
    return str(error)[:200]
