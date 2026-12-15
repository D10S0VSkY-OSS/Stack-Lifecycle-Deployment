# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A workflow stack step as a real deployment, created through the same helpers
as POST /deployments, plus the polling and output capture around it."""

import re

from src.deploy.domain.entities.deploy import DeployCreate
from src.deploy.domain.output_refs import (
    DEPLOYMENT_REF,
    STEP_REF,
    UnresolvedReferenceError,
    sources,
    substitute,
)
from src.shared.contracts.tasks import DeployParams
from src.workflows.application.deploy_guard import (
    consume_approval,
    find_step_deploy,
    guard_step_deploy,
)
from src.workflows.application.ports import WorkflowDesk
from src.workflows.domain.states import NODE_FAILED, NODE_RUNNING, NODE_SUCCESS


def poll_status(desk: WorkflowDesk, task_id: str) -> str:
    """Map a Celery task state to a node outcome (RUNNING/SUCCESS/FAILED)."""
    if not task_id:
        return NODE_RUNNING
    state = desk.task_status(task_id)
    if state == "SUCCESS":
        return NODE_SUCCESS
    if state in ("FAILURE", "REVOKED"):
        return NODE_FAILED
    return NODE_RUNNING


def deploy_name(workflow_id: int, key: str) -> str:
    """Stable per (workflow, step), so every run of the workflow — apply again,
    plan, destroy — acts on the same deployment and terraform state."""
    raw = f"wf-{workflow_id}-{key}"
    return re.sub(r"[^a-zA-Z0-9_-]", "-", raw)[:100]


def stack_default_variables(stack_data) -> dict:
    """The stack's variables with their default values — the same set the deploy
    wizard pre-fills. var_json is {"variable": {name: {type, default, ...}}}.
    A workflow node that doesn't override variables must still deploy with these,
    or terraform runs with an empty tfvars and (for default-gated stacks) creates
    nothing — the "No changes / 0 added" symptom on workflow deploys."""
    var_json = getattr(stack_data, "var_json", None) or {}
    schema = var_json.get("variable", var_json) if isinstance(var_json, dict) else {}
    defaults = {}
    if isinstance(schema, dict):
        for key, meta in schema.items():
            if isinstance(meta, dict) and "default" in meta and meta["default"] is not None:
                defaults[key] = meta["default"]
    return defaults


def _resolve_output_tokens(value, upstream):
    """Replace ${<step>.outputs.<name>} with the outputs upstream steps captured
    (upstream = {step: {name: value}}). A whole-value reference keeps the output's
    type; one that cannot resolve fails the step instead of deploying the token."""

    def lookup(step, name):
        captured = upstream.get(step) or {}
        if name not in captured:
            raise UnresolvedReferenceError(f"step {step!r} has no output {name!r}")
        return captured[name]

    resolved = substitute(value, STEP_REF, lookup)
    # deployment references are resolved later, as the run's user: only authored ones
    if sources(resolved, DEPLOYMENT_REF) - sources(value, DEPLOYMENT_REF):
        raise UnresolvedReferenceError("a step output would form a deployment reference")
    return resolved


async def start_node_deploy(
    desk: WorkflowDesk, run, node, *, action: str | None = None, deploy_id: int | None = None
) -> tuple[int, str]:
    """Enqueue a deployment for a node, returning (deploy_id, task_id).

    `action` overrides the run's (a rollback destroys); `deploy_id` reuses the
    node's existing deployment row (retry, rollback) since its name is unique."""
    spec = node.spec or {}
    squad = spec.get("squad") or run.squad
    stack_name = spec["stack_name"]
    environment = spec["environment"]
    node_vars = spec.get("variables") or {}

    secreto = await desk.cloud_secrets(stack_name, environment, squad)
    stack_data = desk.stack(stack_name)
    # Deploy with the stack's default variables, overridden by anything the node
    # set explicitly — so a workflow node behaves like a manual deployment (which
    # submits the full variable set), instead of an empty tfvars.
    variables = {**stack_default_variables(stack_data), **node_vars}
    # Outputs of upstream steps: ${<step>.outputs.<name>}.
    upstream = {n.key: (n.outputs or {}) for n in desk.nodes(run.id)}
    variables = _resolve_output_tokens(variables, upstream)
    git_repo = stack_data.git_repo
    git_token = desk.git_token(git_repo, squad)
    name = deploy_name(run.workflow_id, node.key)
    # The stack's terraform usually lives in a subdirectory of the repo
    # (stacks.project_path, e.g. "aws_vpc"). A manual deploy uses it; the node
    # must too, or terraform runs from the repo root (no resources / undeclared
    # variable warnings / "0 added"). The node spec may override it.
    project_path = spec.get("project_path") or stack_data.project_path or ""

    # Each node runs the run's action: plan (dry-run), apply or destroy.
    run_action = (action or getattr(run, "action", None) or "apply").lower()
    if run_action not in ("plan", "destroy"):
        run_action = "apply"
    action_label = run_action.capitalize()
    owner, administers = desk.starter(run.username)
    user_id = owner.id if owner else 0
    deploy = DeployCreate(
        name=name,
        squad=squad,
        stack_name=stack_name,
        environment=environment,
        variables=variables,
        project_path=project_path,
    )
    row = find_step_deploy(desk, node, deploy_id, deploy)
    guard_step_deploy(row, action_label, administers)
    # The row keeps its key across runs; a first run mints one in the run's workspace.
    state_key = row.state_key if row is not None else desk.new_state_key()
    params = DeployParams(
        state_key=state_key,
        git_repo=git_repo,
        name=name,
        stack_name=stack_name,
        environment=environment,
        squad=squad,
        branch=stack_data.branch,
        version=stack_data.tf_version,
        iac_type=stack_data.iac_type if stack_data.iac_type else "terraform",
        engine_options=stack_data.engine_options or {},
        variables=variables,
        secreto=secreto,
        project_path=project_path,
        user=run.username or "workflow",
        git_token=git_token,
    )
    task_id = desk.send(run_action, params)
    consume_approval(desk, row, action_label)
    deploy_id = record_deploy(
        desk,
        run,
        node,
        row,
        deploy,
        branch=stack_data.branch,
        action=action_label,
        user_id=user_id,
        task_id=task_id,
        state_key=state_key,
    )
    desk.open_task(
        task_id=task_id,
        task_name=name,
        user_id=user_id,
        deploy_id=deploy_id,
        username=run.username or "workflow",
        squad=squad,
        action=action_label,
    )
    return deploy_id, task_id


def record_deploy(desk: WorkflowDesk, run, node, row, deploy: DeployCreate, **task) -> int:
    """Point the step's existing deployment row (see find_step_deploy) at this
    run and task, or create the row on the step's first run."""
    if row is not None:
        desk.point_at_task(row.id, task["action"], task["task_id"])
        desk.relink(row.id, run.id, node.key, deploy.variables)
        return row.id
    return desk.open_deployment(
        state_key=task.get("state_key"),
        deploy=deploy,
        stack_branch=task["branch"],
        action=task["action"],
        user_id=task["user_id"],
        squad=deploy.squad,
        task_id=task["task_id"],
        username=run.username or "workflow",
        workflow_run_id=run.id,
        workflow_node_key=node.key,
    ).id
