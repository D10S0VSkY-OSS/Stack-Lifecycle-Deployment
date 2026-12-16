# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workflow driver: applies the pure engine decisions by reconciling
in-flight nodes (deploy tasks, delays) and starting ready ones per kind."""

import datetime
import logging

from src.workflows.application.deploy_step import (
    poll_status,
    start_node_deploy,
)
from src.workflows.application.engine import (
    ACTION_AWAIT_APPROVAL,
    ACTION_BLOCK,
    ACTION_BYPASS,
    ACTION_SKIP,
    ACTION_START,
    NodeState,
    compute_run_status,
    decide,
)
from src.workflows.application.ports import WorkflowDesk
from src.workflows.application.steps import START_HANDLERS, delay_elapsed
from src.workflows.domain.states import (
    NODE_BLOCKED,
    NODE_FAILED,
    NODE_PENDING_APPROVAL,
    NODE_RUNNING,
    NODE_SKIPPED,
    NODE_SUCCESS,
)

log = logging.getLogger(__name__)

# Actions that only change the node's status.
_STATUS_FOR_ACTION = {
    ACTION_SKIP: NODE_SKIPPED,
    ACTION_BYPASS: NODE_SKIPPED,
    ACTION_BLOCK: NODE_BLOCKED,
    ACTION_AWAIT_APPROVAL: NODE_PENDING_APPROVAL,
}


def kind_of(node) -> str:
    return (node.spec or {}).get("kind") or "stack"


def node_state(node) -> NodeState:
    spec = node.spec or {}
    result = (node.outputs or {}).get("result") if kind_of(node) == "condition" else None
    return NodeState(
        key=node.key,
        status=node.status,
        needs=node.needs or [],
        requires_approval=bool(node.requires_approval),
        approved=bool(node.approved),
        disabled=bool(node.disabled),
        when=spec.get("when") or "success",
        result=result,
    )


def _capture_outputs(desk: WorkflowDesk, node) -> None:
    """Terraform outputs of a succeeded stack step, for ${key.outputs.x} and
    conditions (best-effort)."""
    if kind_of(node) != "stack":
        return
    try:
        node_deploy = desk.find_deployment(node.deploy_id)
        node.outputs = desk.outputs_of(node_deploy.state_key) or None
    except Exception:
        pass


def _reconcile(desk: WorkflowDesk, node, poll, now) -> None:
    if node.task_id:
        outcome = poll(desk, node.task_id)
    elif kind_of(node) == "delay":
        outcome = NODE_SUCCESS if delay_elapsed(node, now) else NODE_RUNNING
    else:
        return
    if outcome == NODE_RUNNING:
        return
    node.status = outcome
    node.updated_at = now
    if outcome == NODE_FAILED:
        node.error = "deploy task failed"
    else:
        _capture_outputs(desk, node)


async def _start(desk: WorkflowDesk, run, node, start, now) -> None:
    handler = START_HANDLERS.get(kind_of(node), START_HANDLERS["stack"])
    try:
        await handler(desk, run, node, start, now)
    except Exception as err:  # never let one node abort the whole sweep
        log.exception("workflow node %s failed to start", node.key)
        node.status = NODE_FAILED
        node.error = str(err)[:500]


async def advance_run(
    desk: WorkflowDesk, run_id: int, *, start=start_node_deploy, poll=poll_status
):
    """Advance a run: reconcile in-flight nodes, then act on ready ones until
    nothing changes (control steps resolve instantly, so their successors start
    in the same call). `start`/`poll` are injectable for testing.

    One mover at a time: two pages, or a page and the background pass, would start
    the same step twice. Who comes second leaves it to the first."""
    with desk.moving(run_id) as mine:
        if not mine:
            return desk.run(run_id)
        return await _move(desk, run_id, start, poll)


async def _move(desk: WorkflowDesk, run_id: int, start, poll):
    run = desk.run(run_id)
    if run is None or run.status in ("COMPLETED", "FAILED", "CANCELLED"):
        return run
    nodes = desk.nodes(run_id)
    by_key = {n.key: n for n in nodes}
    now = datetime.datetime.now()
    for node in nodes:
        if node.status == NODE_RUNNING:
            _reconcile(desk, node, poll, now)
    for _ in range(len(nodes) + 1):
        actions = decide([node_state(n) for n in nodes])
        changed = False
        for key, action in actions.items():
            node = by_key[key]
            before = node.status
            if action == ACTION_START:
                await _start(desk, run, node, start, now)
            else:
                node.status = _STATUS_FOR_ACTION.get(action, node.status)
            if node.status != before:
                node.updated_at = now
                changed = True
        if not changed:
            break
    run.status = compute_run_status([node_state(n) for n in nodes])
    run.updated_at = now
    desk.save()
    if run.status in ("COMPLETED", "FAILED"):
        desk.run_finished(run)
    return run
