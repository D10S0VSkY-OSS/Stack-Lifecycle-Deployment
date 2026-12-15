# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""DAG workflow execution — deterministic, no LLM.

The decision logic is pure (no DB, no Celery) so it can be unit-tested in
isolation: given the current node states it returns the next action per node.
A thin DB-bound driver (`advance_run`, in the container layer) applies those
actions — polling running deploys and starting ready ones.
"""

from dataclasses import dataclass

from src.workflows.domain.states import (
    NODE_BLOCKED,
    NODE_FAILED,
    NODE_PENDING,
    NODE_PENDING_APPROVAL,
    NODE_RUNNING,
    NODE_SKIPPED,
    NODE_SUCCESS,
    RUN_COMPLETED,
    RUN_FAILED,
    RUN_RUNNING,
    TERMINAL_NODE_STATES,
)

# Actions the driver should apply to a node.
ACTION_NOOP = "NOOP"
ACTION_SKIP = "SKIP"  # disabled -> SKIPPED (counts as satisfied downstream)
ACTION_BYPASS = "BYPASS"  # branch not taken -> SKIPPED (propagates downstream)
ACTION_BLOCK = "BLOCK"  # a dependency failed -> BLOCKED
ACTION_AWAIT_APPROVAL = "AWAIT_APPROVAL"  # ready but needs approval
ACTION_START = "START"  # gate open -> run the step

# Gate verdicts before approval is considered.
_READY, _WAIT, _BLOCK, _BYPASS = "ready", "wait", "block", "bypass"


@dataclass
class NodeState:
    key: str
    status: str
    needs: list
    requires_approval: bool = False
    approved: bool = False
    disabled: bool = False
    # Which outcome of the needs opens this node: success (default), failure,
    # always, or true/false of an upstream condition node.
    when: str = "success"
    # Boolean outcome of a finished condition node (None for other kinds).
    result: bool | None = None


def truthy(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def interpolate_disabled(raw, run_vars: dict) -> bool:
    """Resolve a node's `disabled` which may be a literal or a "${VAR}" token."""
    if isinstance(raw, str):
        token = raw.strip()
        if token.startswith("${") and token.endswith("}"):
            return truthy(run_vars.get(token[2:-1]))
        return truthy(token)
    return truthy(raw)


def _outcome(dep: NodeState | None) -> str:
    """Classify a dependency: ok / failed / bypassed / pending.

    A disabled skip counts as satisfied (legacy semantics); a branch that was not
    taken is "bypassed" and propagates to the nodes that need it."""
    if dep is None:
        return "pending"
    if dep.status == NODE_SUCCESS or (dep.status == NODE_SKIPPED and dep.disabled):
        return "ok"
    if dep.status == NODE_SKIPPED:
        return "bypassed"
    return {NODE_FAILED: "failed", NODE_BLOCKED: "blocked"}.get(dep.status, "pending")


def _gate_success(outcomes: list[str], deps: list) -> str:
    if any(o in ("failed", "blocked") for o in outcomes):
        return _BLOCK
    if "pending" in outcomes:
        return _WAIT
    if outcomes and all(o == "bypassed" for o in outcomes):
        return _BYPASS
    return _READY


def _gate_failure(outcomes: list[str], deps: list) -> str:
    if "pending" in outcomes:
        return _WAIT
    # Only a step that ran and failed triggers its failure path.
    return _READY if "failed" in outcomes else _BYPASS


def _gate_always(outcomes: list[str], deps: list) -> str:
    if "pending" in outcomes:
        return _WAIT
    if outcomes and all(o == "bypassed" for o in outcomes):
        return _BYPASS
    return _READY


def _gate_branch(expected: bool):
    def gate(outcomes: list[str], deps: list) -> str:
        if "pending" in outcomes:
            return _WAIT
        if any(o in ("failed", "blocked") for o in outcomes):
            return _BLOCK
        taken = any(
            d.result is expected for d in deps if d is not None and d.status == NODE_SUCCESS
        )
        return _READY if taken else _BYPASS

    return gate


GATES = {
    "success": _gate_success,
    "failure": _gate_failure,
    "always": _gate_always,
    "true": _gate_branch(True),
    "false": _gate_branch(False),
}

_VERDICT_ACTION = {_WAIT: ACTION_NOOP, _BLOCK: ACTION_BLOCK, _BYPASS: ACTION_BYPASS}


def _decide_one(node: NodeState, by_key: dict) -> str:
    if node.disabled:
        return ACTION_SKIP
    deps = [by_key.get(dep) for dep in node.needs]
    verdict = GATES.get(node.when, _gate_success)([_outcome(d) for d in deps], deps)
    if verdict != _READY:
        return _VERDICT_ACTION[verdict]
    if node.requires_approval and not node.approved:
        return ACTION_AWAIT_APPROVAL
    return ACTION_START


def decide(nodes: list[NodeState]) -> dict[str, str]:
    """Return {node_key: action} for every non-terminal, non-running node.

    Each node's `when` gate reads the outcomes of its needs: a success node starts
    once every need succeeded (a branch not taken is ignored unless all were not
    taken), a failure node only if a need failed, a true/false node on the result
    of an upstream condition. Nodes whose gate can never open are SKIPPED so the
    run always resolves."""
    by_key = {n.key: n for n in nodes}
    return {
        n.key: _decide_one(n, by_key)
        for n in nodes
        if n.status not in TERMINAL_NODE_STATES and n.status != NODE_RUNNING
    }


def compute_run_status(nodes: list[NodeState]) -> str:
    """Overall run status from node states."""
    states = [n.status for n in nodes]
    if all(s in (NODE_SUCCESS, NODE_SKIPPED) for s in states):
        return RUN_COMPLETED
    active = any(s in (NODE_RUNNING, NODE_PENDING, NODE_PENDING_APPROVAL) for s in states)
    if not active and any(s in (NODE_FAILED, NODE_BLOCKED) for s in states):
        return RUN_FAILED
    return RUN_RUNNING
