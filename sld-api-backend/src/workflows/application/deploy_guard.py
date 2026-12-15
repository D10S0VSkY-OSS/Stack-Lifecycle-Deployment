# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Which deployment row a workflow step acts on, and the guards the manual
update/destroy handlers apply to it: protection and the approval gate."""

from src.deploy.domain.entities.deploy import DeployCreate
from src.workflows.application.ports import WorkflowDesk


class StepBlocked(ValueError):
    """The step may not touch its deployment; the node fails with this reason."""


def find_step_deploy(desk: WorkflowDesk, node, deploy_id, deploy: DeployCreate):
    """The given row (retry, rollback), else the one an earlier run of this
    workflow created for the step. A manual deployment that happens to share
    the name is never picked up."""
    if deploy_id:
        return desk.find_deployment(deploy_id)
    found = desk.named_deployment(deploy.name, deploy.squad, deploy.environment)
    owned = found is not None and found.workflow_node_key == node.key
    return found if owned and found.stack_name == deploy.stack_name else None


def guard_step_deploy(row, action_label: str, approver_is_master: bool) -> None:
    """Same rules as PUT/DELETE /deployments: a protected deployment is never
    changed or destroyed; one that requires approval is only applied once an
    Infrastructure admin approved it (a master launching the run is that
    approval). Plans change nothing and pass."""
    if row is None or action_label == "Plan":
        return
    if getattr(row, "protected", False):
        raise StepBlocked(f"deployment {row.name} is protected; unprotect it first")
    needs_approval = getattr(row, "requires_approval", False) and not getattr(
        row, "approved", False
    )
    if action_label == "Apply" and needs_approval and not approver_is_master:
        raise StepBlocked(f"deployment {row.name} requires Infrastructure-admin approval")


def consume_approval(desk: WorkflowDesk, row, action_label: str) -> None:
    """An approval is one-shot, as for a manual apply."""
    if row is not None and action_label == "Apply" and getattr(row, "requires_approval", False):
        desk.spend_approval(row.id)
