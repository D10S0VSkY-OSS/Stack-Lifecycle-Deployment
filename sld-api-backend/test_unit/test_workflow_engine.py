# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""DAG engine decision logic — the heart of the workflow orchestrator.

Pure functions, no DB/Celery, so the dependency ordering, approval gating,
disabled-skipping and failure propagation are tested deterministically.
"""

from src.workflows.application.engine import (
    ACTION_AWAIT_APPROVAL,
    ACTION_BLOCK,
    ACTION_SKIP,
    ACTION_START,
    NodeState,
    compute_run_status,
    decide,
    interpolate_disabled,
)
from src.workflows.domain.states import (
    NODE_FAILED,
    NODE_PENDING,
    NODE_RUNNING,
    NODE_SKIPPED,
    NODE_SUCCESS,
    RUN_COMPLETED,
    RUN_FAILED,
    RUN_RUNNING,
)


def _n(
    key, status=NODE_PENDING, needs=None, requires_approval=False, approved=False, disabled=False
):
    return NodeState(key, status, needs or [], requires_approval, approved, disabled)


def test_roots_start_dependents_wait():
    # vpc has no deps -> START; db/eks need vpc -> wait (NOOP)
    nodes = [_n("vpc"), _n("db", needs=["vpc"]), _n("eks", needs=["vpc"])]
    actions = decide(nodes)
    assert actions["vpc"] == ACTION_START
    assert actions["db"] not in (ACTION_START,)
    assert actions["eks"] not in (ACTION_START,)


def test_dependents_start_in_parallel_after_dep_succeeds():
    nodes = [
        _n("vpc", status=NODE_SUCCESS),
        _n("db", needs=["vpc"]),
        _n("eks", needs=["vpc"]),
    ]
    actions = decide(nodes)
    # both dependents become ready at once (parallel branches)
    assert actions["db"] == ACTION_START
    assert actions["eks"] == ACTION_START


def test_requires_approval_gates_until_approved():
    base = [_n("vpc", status=NODE_SUCCESS), _n("db", needs=["vpc"], requires_approval=True)]
    assert decide(base)["db"] == ACTION_AWAIT_APPROVAL
    base[1].approved = True
    assert decide(base)["db"] == ACTION_START


def test_disabled_node_is_skipped_and_unblocks_dependents():
    # billing disabled -> SKIP; a dependent of billing treats SKIPPED as satisfied
    nodes = [
        _n("db", status=NODE_SUCCESS),
        _n("billing", needs=["db"], disabled=True),
    ]
    assert decide(nodes)["billing"] == ACTION_SKIP
    # once skipped, a node needing billing can start
    # (a disabled node keeps disabled=True once SKIPPED; a skip without it is a
    # branch not taken, which propagates instead)
    nodes2 = [_n("billing", status=NODE_SKIPPED, disabled=True), _n("app", needs=["billing"])]
    assert decide(nodes2)["app"] == ACTION_START


def test_failed_dependency_blocks_dependent():
    nodes = [_n("vpc", status=NODE_FAILED), _n("db", needs=["vpc"])]
    assert decide(nodes)["db"] == ACTION_BLOCK


def test_run_status_transitions():
    assert compute_run_status([_n("a", status=NODE_RUNNING)]) == RUN_RUNNING
    assert (
        compute_run_status([_n("a", status=NODE_SUCCESS), _n("b", status=NODE_SKIPPED)])
        == RUN_COMPLETED
    )
    # a failure with nothing else active -> failed
    assert compute_run_status([_n("a", status=NODE_FAILED)]) == RUN_FAILED
    # a failure but another node still running -> still running
    assert (
        compute_run_status([_n("a", status=NODE_FAILED), _n("b", status=NODE_RUNNING)])
        == RUN_RUNNING
    )


def test_interpolate_disabled():
    assert interpolate_disabled(True, {}) is True
    assert interpolate_disabled(False, {}) is False
    assert interpolate_disabled("${DISABLE}", {"DISABLE": "true"}) is True
    assert interpolate_disabled("${DISABLE}", {"DISABLE": "false"}) is False
    assert interpolate_disabled("${DISABLE}", {}) is False  # missing -> not disabled


# --- branching: when gates, conditions, failure paths, joins ---------------

from src.workflows.application.engine import ACTION_BYPASS, ACTION_NOOP  # noqa: E402


def _w(key, when, needs, status=NODE_PENDING, result=None):
    return NodeState(key, status, needs, when=when, result=result)


def test_condition_branch_taken_and_not_taken():
    cond = NodeState("check", NODE_SUCCESS, [], result=True)
    nodes = [cond, _w("blue", "true", ["check"]), _w("green", "false", ["check"])]
    actions = decide(nodes)
    assert actions["blue"] == ACTION_START
    assert actions["green"] == ACTION_BYPASS


def test_branch_not_taken_propagates_but_join_runs():
    nodes = [
        NodeState("a", NODE_SUCCESS, []),
        NodeState("b", NODE_SKIPPED, []),  # branch not taken (not disabled)
        NodeState("after_b", NODE_PENDING, ["b"]),
        NodeState("join", NODE_PENDING, ["a", "b"]),
    ]
    actions = decide(nodes)
    assert actions["after_b"] == ACTION_BYPASS
    assert actions["join"] == ACTION_START


def test_join_waits_for_all_needs():
    nodes = [
        NodeState("a", NODE_SUCCESS, []),
        NodeState("b", NODE_RUNNING, []),
        NodeState("join", NODE_PENDING, ["a", "b"]),
    ]
    assert decide(nodes)["join"] == ACTION_NOOP


def test_failure_path_runs_only_on_failure():
    failed = [NodeState("deploy", NODE_FAILED, []), _w("rollback", "failure", ["deploy"])]
    assert decide(failed)["rollback"] == ACTION_START
    ok = [NodeState("deploy", NODE_SUCCESS, []), _w("rollback", "failure", ["deploy"])]
    assert decide(ok)["rollback"] == ACTION_BYPASS
    # a step that never ran (blocked) has nothing to roll back
    blocked = [NodeState("deploy", "BLOCKED", []), _w("rollback", "failure", ["deploy"])]
    assert decide(blocked)["rollback"] == ACTION_BYPASS


def test_success_successor_of_failed_step_is_blocked():
    nodes = [NodeState("deploy", NODE_FAILED, []), _w("smoke", "success", ["deploy"])]
    assert decide(nodes)["smoke"] == ACTION_BLOCK


def test_approval_blocks_until_approved_even_after_branch():
    gate = NodeState("gate", NODE_PENDING, ["dev"], requires_approval=True)
    nodes = [NodeState("dev", NODE_SUCCESS, []), gate, NodeState("pro", NODE_PENDING, ["gate"])]
    actions = decide(nodes)
    assert actions["gate"] == ACTION_AWAIT_APPROVAL
    assert actions["pro"] == ACTION_NOOP


def test_failed_run_with_rollback_resolves():
    nodes = [
        NodeState("deploy", NODE_FAILED, []),
        NodeState("rollback", NODE_SUCCESS, ["deploy"], when="failure"),
        NodeState("smoke", "BLOCKED", ["deploy"]),
    ]
    assert compute_run_status(nodes) == RUN_FAILED
