# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What starting a node does, per kind. Each handler moves the node to RUNNING
(something in flight) or straight to a terminal state (control steps)."""

import datetime

from src.workflows.application.engine import truthy
from src.workflows.domain.states import (
    NODE_FAILED,
    NODE_RUNNING,
    NODE_SUCCESS,
)

_OPS = {
    "eq": lambda a, b: str(a).lower() == str(b).lower(),
    "ne": lambda a, b: str(a).lower() != str(b).lower(),
    "gt": lambda a, b: float(a) > float(b),
    "lt": lambda a, b: float(a) < float(b),
    "contains": lambda a, b: str(b) in (a if isinstance(a, list) else str(a)),
    "exists": lambda a, b: a is not None,
    "truthy": lambda a, b: truthy(a),
}


def evaluate_condition(condition: dict, outputs_by_node: dict) -> bool:
    """`<node>.outputs.<output> <op> <value>`. A missing output raises
    ValueError (except for `exists`): the else path must not be taken silently."""
    op = condition.get("op") or "eq"
    actual = (outputs_by_node.get(condition["node"]) or {}).get(condition["output"])
    if actual is None and op != "exists":
        raise ValueError(f"output {condition['output']} of {condition['node']} is not available")
    try:
        return bool(_OPS[op](actual, condition.get("value")))
    except (TypeError, ValueError) as err:
        raise ValueError(f"cannot compare {actual!r} {op} {condition.get('value')!r}") from err


def _succeed(node, outputs=None) -> None:
    node.status = NODE_SUCCESS
    if outputs is not None:
        node.outputs = outputs


async def _start_stack(desk, run, node, start, now) -> None:
    node.deploy_id, node.task_id = await start(desk, run, node, deploy_id=node.deploy_id)
    node.status = NODE_RUNNING


async def _start_rollback(desk, run, node, start, now) -> None:
    target = desk.node(run.id, (node.spec or {}).get("target"))
    if (run.action or "apply") == "plan" or target is None or not target.deploy_id:
        return _succeed(node, {"rolled_back": False})
    node.deploy_id, node.task_id = await start(
        desk, run, target, action="destroy", deploy_id=target.deploy_id
    )
    node.status = NODE_RUNNING


async def _start_condition(desk, run, node, start, now) -> None:
    outputs = {n.key: (n.outputs or {}) for n in desk.nodes(run.id)}
    try:
        _succeed(node, {"result": evaluate_condition(node.spec["condition"], outputs)})
    except ValueError as err:
        node.status = NODE_FAILED
        node.error = str(err)[:500]


async def _start_delay(desk, run, node, start, now) -> None:
    seconds = int((node.spec or {}).get("delay_seconds") or 0)
    node.outputs = {"until": (now + datetime.timedelta(seconds=seconds)).isoformat()}
    node.status = NODE_RUNNING


async def _start_notify(desk, run, node, start, now) -> None:
    message = (node.spec or {}).get("message") or f"Workflow run {run.id} reached {node.key}"
    desk.log_activity(run.username or "workflow", run.squad, message[:200])
    _succeed(node)


async def _pass_through(desk, run, node, start, now) -> None:
    _succeed(node)


START_HANDLERS = {
    "stack": _start_stack,
    "rollback": _start_rollback,
    "condition": _start_condition,
    "delay": _start_delay,
    "notify": _start_notify,
    "approval": _pass_through,
    "join": _pass_through,
    "trigger": _pass_through,
}


def delay_elapsed(node, now: datetime.datetime) -> bool:
    until = (node.outputs or {}).get("until")
    return bool(until) and now >= datetime.datetime.fromisoformat(until)
