# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Create a deployment and queue its first run; through the desk and the apply gate.

The caller has decided who may deploy where. `can_override` is
`deployments:approve` at the target: it skips an enforced apply gate
and a stack's approval gate. OPA admission and the deploy lock apply to everybody.
"""

from src.deploy.application.apply_gate import ApplyGate, check_apply_gate
from src.deploy.application.ports import LaunchDesk
from src.shared.contracts.tasks import DeployParams
from src.shared_kernel.domain.errors import DomainError


class LaunchFailedError(DomainError):
    """The job could not be queued or recorded; the message says why."""

    code = "BAD_REQUEST"


def _params(desk: LaunchDesk, deploy, stack_data, squad, secreto, user, state_key) -> DeployParams:
    branch = deploy.stack_branch or stack_data.branch
    # Per-deployment Terraform version override; falls back to the stack's version.
    tf_ver = (getattr(deploy, "tf_version", None) or "").strip() or stack_data.tf_version
    return DeployParams(
        git_repo=stack_data.git_repo,
        name=deploy.name,
        stack_name=deploy.stack_name,
        environment=deploy.environment,
        squad=squad,
        branch=branch,
        version=tf_ver,
        iac_type=stack_data.iac_type if stack_data.iac_type else "terraform",
        engine_options=stack_data.engine_options or {},
        variables=deploy.variables,
        secreto=secreto,
        variables_file=deploy.tfvar_file,
        project_path=deploy.project_path,
        user=user.username,
        git_token=desk.git_token(stack_data.git_repo, squad),
        state_key=state_key,
    )


def _record(desk: LaunchDesk, deploy, state_key, branch, task_id, action, squad, user):
    db_deploy = desk.open_deployment(
        state_key=state_key,
        deploy=deploy,
        stack_branch=branch,
        task_id=task_id,
        action=action,
        squad=squad,
        user_id=user.id,
        username=user.username,
    )
    db_task = desk.open_task(
        task_id=task_id,
        task_name=f"{deploy.stack_name}-{squad}-{deploy.environment}-{deploy.name}",
        user_id=user.id,
        deploy_id=db_deploy.id,
        username=user.username,
        squad=squad,
        action=action,
    )
    return db_deploy, db_task


async def launch_deployment(
    desk: LaunchDesk,
    gate: ApplyGate,
    deploy,
    user,
    can_override: bool,
    source=None,
    plan_only=False,
):
    """Answer (deployment row, task row); deploy.squad and environment are v1 strings.
    plan_only: the first run is a plan, as v1 POST /plan/ (no apply gate to pass)."""
    squad = deploy.squad
    if not plan_only:
        check_apply_gate(gate, deploy.stack_name, squad, can_override)
    secreto = await desk.cloud_secrets(deploy.stack_name, deploy.environment, squad)
    stack_data = desk.stack(deploy.stack_name)
    deploy.variables = desk.checked_variables(
        stack_data, deploy.variables, deploy.tfvar_file, source, user
    )
    # No path of its own: the stack's folder, as import and workflows do; the repo
    # root has nothing to run when the stack lives in a subfolder.
    if not (deploy.project_path or "").strip():
        deploy.project_path = stack_data.project_path or ""
    desk.ensure_free_name(deploy.name, squad, deploy.environment, deploy.stack_name)
    state_key = desk.new_state_key()
    desk.hold(state_key)
    # A gated stack: below an approver the first run is a plan and the deployment
    # waits for approval; the redeploy path runs the apply once approved.
    gate_to_plan = bool(getattr(stack_data, "requires_admin_approval", False)) and not can_override
    action = "Plan" if gate_to_plan or plan_only else "Apply"
    db_deploy = None
    try:
        desk.check_cron(deploy.start_time)
        desk.check_cron(deploy.destroy_time)
        params = _params(desk, deploy, stack_data, squad, secreto, user, state_key)
        task_id = desk.send(action.lower(), params)
        branch = deploy.stack_branch or stack_data.branch
        db_deploy, db_task = _record(desk, deploy, state_key, branch, task_id, action, squad, user)
        if gate_to_plan:
            desk.require_approval(db_deploy.id)
        desk.announce_start(db_deploy, deploy, squad, task_id)
        desk.scan(stack_data, squad, deploy.environment, user.username)
        return db_deploy, db_task
    except Exception as err:
        if desk.is_refusal(err):  # policy denials (403) and refusals (503) keep their status
            raise
        raise LaunchFailedError(str(err)) from err
    finally:
        if db_deploy is not None:
            desk.mirror_schedules(db_deploy.id, user.id)
