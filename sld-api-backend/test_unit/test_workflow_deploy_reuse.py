# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A workflow step keeps one deployment across runs (so a destroy run reaches
what an apply run created) and obeys that deployment's protection and
approval gate, like the manual update/destroy handlers."""

from types import SimpleNamespace

import pytest

from src.deploy.domain.entities.deploy import DeployCreate
from src.workflows.application import deploy_guard, deploy_step
from src.workflows.application.deploy_guard import StepBlocked, guard_step_deploy


class FakeDesk:
    def __init__(self, existing=None):
        self.existing, self.created, self.updated, self.relinked = existing, [], [], []
        self.approvals = []

    def named_deployment(self, name, squad, environment):
        return self.existing

    def find_deployment(self, deploy_id):
        return self.existing

    def point_at_task(self, deploy_id, action, task_id):
        self.updated.append((deploy_id, action, task_id))

    def relink(self, deploy_id, run_id, key, variables):
        self.relinked.append((deploy_id, run_id, key))

    def spend_approval(self, deploy_id):
        self.approvals.append(deploy_id)

    def open_deployment(self, **kw):
        self.created.append(kw)
        return SimpleNamespace(id=99)


NODE = SimpleNamespace(key="vpc")
RUN = SimpleNamespace(id=3, workflow_id=7, username="ana")
DEPLOY = DeployCreate(
    name="wf-7-vpc",
    squad="team",
    stack_name="aws_vpc",
    environment="dev",
    variables={},
    project_path="",
)


def _row(**kw):
    base = {"id": 41, "name": "wf-7-vpc", "stack_name": "aws_vpc", "workflow_node_key": "vpc"}
    return SimpleNamespace(**{**base, **kw})


def test_name_is_stable_per_workflow_step():
    assert deploy_step.deploy_name(7, "vpc") == "wf-7-vpc"


def test_destroy_run_reuses_the_apply_runs_deployment():
    fake = FakeDesk(_row())
    row = deploy_guard.find_step_deploy(fake, NODE, None, DEPLOY)
    assert row.id == 41
    task = {"branch": "main", "action": "Destroy", "user_id": 1, "task_id": "t-3"}
    assert deploy_step.record_deploy(fake, RUN, NODE, row, DEPLOY, **task) == 41
    assert fake.updated == [(41, "Destroy", "t-3")] and fake.relinked == [(41, 3, "vpc")]
    assert fake.created == []


def test_manual_namesake_is_not_picked_up():
    fake = FakeDesk(_row(workflow_node_key=None))
    assert deploy_guard.find_step_deploy(fake, NODE, None, DEPLOY) is None


@pytest.mark.parametrize("action", ["Apply", "Destroy"])
def test_protected_deployment_blocks_apply_destroy_retry_rollback(action):
    # retry and rollback reach the same guard with an explicit deploy_id
    with pytest.raises(StepBlocked, match="protected"):
        guard_step_deploy(_row(protected=True), action, approver_is_master=True)
    guard_step_deploy(_row(protected=True), "Plan", approver_is_master=False)


def test_approval_gate_on_apply():
    pending = _row(requires_approval=True, approved=False)
    with pytest.raises(StepBlocked, match="approval"):
        guard_step_deploy(pending, "Apply", approver_is_master=False)
    guard_step_deploy(pending, "Apply", approver_is_master=True)  # master = approval
    guard_step_deploy(pending, "Destroy", approver_is_master=False)  # as manual destroy
    fake = FakeDesk(None)
    deploy_guard.consume_approval(fake, _row(requires_approval=True, approved=True), "Apply")
    assert fake.approvals == [41]


def test_explicit_deploy_id_is_resolved_for_retry_and_rollback():
    fake = FakeDesk(_row(protected=True))
    row = deploy_guard.find_step_deploy(fake, NODE, 41, DEPLOY)
    with pytest.raises(StepBlocked):
        guard_step_deploy(row, "Destroy", approver_is_master=False)
