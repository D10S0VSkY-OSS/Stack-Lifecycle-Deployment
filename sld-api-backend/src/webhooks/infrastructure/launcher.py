# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Runs what a trigger points at, as the user who made it.

A call proves who sends it, not that a person agreed: it never counts as an approval,
even when the trigger's owner may approve.
"""

from sqlalchemy.orm import Session

from src.scheduler.infrastructure.models import Schedule
from src.scheduler.infrastructure.runner import (
    ScheduleRefused,
    authorize,
    dispatch_action,
    keep_sent_locks,
    release_unsent_locks,
)
from src.tenancy.infrastructure import legacy_rows
from src.tenancy.infrastructure.acting import context_of
from src.users.infrastructure.models import User
from src.webhooks.infrastructure.models import WebhookTrigger
from src.workflows.application import runs_v2
from src.workflows.application.definition import normalize
from src.workflows.application.deploy_step import deploy_name
from src.workflows.application.workflow_dto import RunCreate
from src.workflows.infrastructure.sql_workflows import SqlWorkflowRuns, SqlWorkflows
from src.workflows.infrastructure.workflow_desk import SqlWorkflowDesk


class _NeverApproves:
    """The owner's rights without the one to approve."""

    def __init__(self, policy) -> None:
        self._policy, self.workspace_id = policy, policy.workspace_id

    def allows(self, user_id, scope, permission) -> bool:
        return permission != "deployments:approve" and self._policy.allows(
            user_id, scope, permission
        )


async def _deployment(db: Session, trigger: WebhookTrigger, policy, _variables: dict) -> str:
    asked = Schedule(  # never stored: the shape the dispatcher's gates read
        target_kind="deploy",
        target_id=trigger.target_id,
        deploy_id=trigger.target_id,
        action=trigger.action,
        created_by=trigger.created_by,
    )
    item = {"target_kind": "deploy", "target_id": trigger.target_id, "action": trigger.action}
    try:
        owner = authorize(db, asked, _NeverApproves(policy))
        ref = await dispatch_action(db, item, owner.username)
    except Exception:
        db.rollback()
        release_unsent_locks(db)
        raise
    keep_sent_locks(db)
    return ref


def _check_approvals(desk: SqlWorkflowDesk, workflow) -> None:
    # shortcut: asked when the call arrives; a step whose deployment starts to need approval
    # during the run still passes if the owner administers. Mark the run to close it.
    steps = normalize((workflow.definition or {}).get("environments", {}))
    for key, step in steps.items():
        if step.get("kind", "stack") != "stack":
            continue
        squad = step.get("squad") or workflow.squad
        row = desk.named_deployment(deploy_name(workflow.id, key), squad, step["environment"])
        if row is not None and row.requires_approval and not row.approved:
            raise ScheduleRefused("APPROVAL_REQUIRED: a step's deployment awaits approval")


async def _workflow(db: Session, trigger: WebhookTrigger, policy, variables: dict) -> str:
    owner = db.get(User, trigger.created_by) if trigger.created_by else None
    if owner is None or not owner.is_active:
        raise ScheduleRefused("NO_OWNER: the trigger's owner is gone or disabled")
    ws, desk = trigger.workspace_id, SqlWorkflowDesk(db)
    context = context_of(ws, policy, owner)
    flows = SqlWorkflows(db, ws, context.visible_projects("workflows:run"))
    runs = SqlWorkflowRuns(db, ws, context.visible_projects("workflows:run"))
    workflow = flows.find(str(trigger.target_id))
    if workflow is not None and trigger.action == "apply":
        _check_approvals(desk, workflow)
    started = await runs_v2.start_run(
        desk,
        flows,
        runs,
        context,
        lambda squad: legacy_rows.project_of_squad(db.connection(), ws, squad),
        str(trigger.target_id),
        RunCreate(action=trigger.action, variables=variables),
    )
    return started.id


_LAUNCH = {"deployment": _deployment, "workflow": _workflow}


async def launch(db: Session, trigger: WebhookTrigger, policy, variables: dict) -> str:
    """The task or workflow run it started; any refusal raises."""
    return await _LAUNCH[trigger.target_kind](db, trigger, policy, variables)
