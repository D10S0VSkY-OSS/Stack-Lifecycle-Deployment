# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Runs of a workflow (v2): start, advance, cancel, and decide on or retry one step.

Casbin is asked before the engine (runner.advance_run) moves anything.
"""

from src.shared_kernel.domain.errors import ConflictError, NotFoundError
from src.tenancy.application.guards import found, require
from src.workflows.application.ports import WorkflowDesk
from src.workflows.application.retry import nodes_to_reset
from src.workflows.application.run_plan import plan_nodes
from src.workflows.application.runner import advance_run
from src.workflows.application.workflow_access import check_decision, check_run, check_steps
from src.workflows.application.workflow_dto import RunCreate, RunOut
from src.workflows.domain.states import NODE_FAILED, NODE_PENDING, NODE_PENDING_APPROVAL


def view(runs, run) -> RunOut:
    return RunOut.of(run, runs.nodes(run))


async def start_run(
    desk: WorkflowDesk, workflows, runs, context, project_of, workflow_id: str, data: RunCreate
):
    workflow = found(workflows, workflow_id, "workflow")
    environments = check_run(context, workflow, data.action, project_of)
    run = desk.open_run(workflow, context.principal.username, data.variables, data.action)
    for node in plan_nodes(environments, workflow.squad, data.action, data.variables):
        desk.open_node(run.id, **node)
    run.status = "RUNNING"
    desk.save()
    await advance_run(desk, run.id)
    return view(runs, found(runs, str(run.id), "workflow run"))


async def advance(desk: WorkflowDesk, runs, context, run_id: str) -> RunOut:
    run = found(runs, run_id, "workflow run")
    require(context, "workflows:run", run.project_id)  # it starts ready steps
    await advance_run(desk, run.id)
    return view(runs, found(runs, run_id, "workflow run"))


def cancel(runs, context, run_id: str) -> RunOut:
    run = found(runs, run_id, "workflow run")
    require(context, "workflows:write", run.project_id)
    if run.status in ("PENDING", "RUNNING"):
        run.status = "CANCELLED"
        runs.save()
    return view(runs, run)


def _node(runs, run, key: str):
    node = next((n for n in runs.nodes(run) if n.key == key), None)
    if node is None:
        raise NotFoundError("no such step")
    return node


async def decide(desk: WorkflowDesk, runs, context, run_id: str, key: str, approve: bool) -> RunOut:
    """Approve a gate, or reject it so its failure path runs next."""
    run = found(runs, run_id, "workflow run")
    node = _node(runs, run, key)
    check_decision(context, run, node)
    if approve:
        node.approved = True
    elif node.status != NODE_PENDING_APPROVAL:
        raise ConflictError("the step is not waiting for approval", "NOT_WAITING")
    else:
        node.status, node.error = NODE_FAILED, f"Rejected by {context.principal.username}"
    runs.save()
    await advance_run(desk, run.id)
    return view(runs, found(runs, run_id, "workflow run"))


async def retry(desk: WorkflowDesk, runs, context, project_of, run_id: str, key: str) -> RunOut:
    """Run a failed or blocked step again, and everything downstream of it."""
    run = found(runs, run_id, "workflow run")
    require(context, "workflows:run", run.project_id)
    if run.status == "CANCELLED":
        require(context, "workflows:write", run.project_id)
    nodes = runs.nodes(run)
    try:
        keys = nodes_to_reset({n.key: (n.status, n.needs or []) for n in nodes}, key)
    except ValueError as err:
        raise ConflictError(str(err), "NOT_RETRYABLE") from None
    specs = {n.key: n.spec or {} for n in nodes}
    check_steps(context, specs, run.squad, run.action or "apply", project_of, keys)
    for node in (n for n in nodes if n.key in keys):
        node.status, node.task_id, node.error, node.outputs = NODE_PENDING, None, None, None
        node.approved = False
    run.status = "RUNNING"
    runs.save()
    await advance_run(desk, run.id)
    return view(runs, found(runs, run_id, "workflow run"))
