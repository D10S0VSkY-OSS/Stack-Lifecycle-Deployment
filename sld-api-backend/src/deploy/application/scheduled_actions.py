# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Run a single action against an existing deployment, on behalf of the
scheduler (no interactive user). Assembles DeployParams from the deployment's
stored data + its stack, enqueues the right worker task, and records it so the
UI tracks the run. Reused by the v2 dispatcher.
"""

from src.deploy.application.ports import RunDesk
from src.deploy.domain.power import POWER_ACTIONS
from src.shared.contracts.tasks import DeployParams

# action -> the label stored on the deployment and the task
_LABELS = {
    "apply": "Apply",
    "destroy": "Destroy",
    "plan": "Plan",
    "drift": "Drift",
    "power_off": "PowerOff",
    "power_on": "PowerOn",
}


async def run_scheduled_action(
    desk: RunDesk, deploy_id: int, action: str, username: str = "schedule"
) -> str:
    """Enqueue `action` for the deployment and return the new task id.

    Raises ValueError for an unknown action. A missing deployment or a provider/queue
    error propagates so the dispatcher can record it as the schedule's status.
    """
    action = (action or "").lower()
    if action not in _LABELS:
        raise ValueError(f"unsupported scheduled action: {action!r}")

    deploy_data = desk.deployment(deploy_id)
    params = await _params(desk, deploy_data, username)
    if action in POWER_ACTIONS:
        desk.settle_power(deploy_id)
    # Power on restores what power off saved (the job falls back to the state).
    params.power_restore = desk.saved_power(deploy_id) if action == "power_on" else {}

    task_id = desk.send(action, params)
    if action in POWER_ACTIONS:
        desk.record_power(deploy_id, action, task_id)
    _track(desk, deploy_data, _LABELS[action], task_id, username)
    return task_id


async def _params(desk: RunDesk, deploy_data, username: str) -> DeployParams:
    squad = deploy_data.squad
    stack_data = desk.stack(deploy_data.stack_name)
    secreto = await desk.cloud_secrets(deploy_data.stack_name, deploy_data.environment, squad)
    # Same version the deployment runs with: its override, else the stack default.
    tf_ver = deploy_data.tf_version or stack_data.tf_version
    return DeployParams(
        state_key=deploy_data.state_key,
        git_repo=stack_data.git_repo,
        name=deploy_data.name,
        stack_name=deploy_data.stack_name,
        environment=deploy_data.environment,
        squad=squad,
        branch=deploy_data.stack_branch,
        iac_type=stack_data.iac_type if stack_data.iac_type else "terraform",
        engine_options=stack_data.engine_options or {},
        version=tf_ver,
        variables=deploy_data.variables,
        secreto=secreto,
        variables_file=deploy_data.tfvar_file,
        # Rows created blank before launch defaulted it run in the stack's folder.
        project_path=deploy_data.project_path or stack_data.project_path or "",
        user=username,
        git_token=desk.git_token(stack_data.git_repo, squad),
    )


def _track(desk: RunDesk, deploy_data, label: str, task_id: str, username: str) -> None:
    """Point the deployment at the new task and log it so the UI can stream/track."""
    desk.point_at_task(deploy_data.id, label, task_id)
    desk.open_task(
        task_id=task_id,
        task_name=(
            f"{deploy_data.stack_name}-{deploy_data.squad}-{deploy_data.environment}"
            f"-{deploy_data.name}"
        ),
        user_id=deploy_data.user_id,
        deploy_id=deploy_data.id,
        username=username,
        squad=deploy_data.squad,
        action=label,
    )
