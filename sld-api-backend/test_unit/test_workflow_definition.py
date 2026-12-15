# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workflow definition: DTO round-trip, validation, run planning, conditions
and retry scope — all pure."""

import pytest

from src.workflows.application.definition import normalize, validate
from src.workflows.application.dto import WorkflowCreate
from src.workflows.application.retry import nodes_to_reset
from src.workflows.application.run_plan import plan_nodes
from src.workflows.application.steps import evaluate_condition

STACKS = {
    "aws_vpc": None,
    "aws_app": None,
    "secret_stack": "stack secret_stack is not available to you",
}


def _stack_error(name):
    return STACKS[name] if name in STACKS else f"stack {name} does not exist"


def _branching():
    return {
        "vpc": {"stack_name": "aws_vpc", "environment": "dev", "position": {"x": 1, "y": 2}},
        "check": {
            "kind": "condition",
            "needs": ["vpc"],
            "condition": {"node": "vpc", "output": "ha", "op": "truthy"},
        },
        "app": {"stack_name": "aws_app", "environment": "dev", "needs": ["check"], "when": "true"},
        "notify": {"kind": "notify", "needs": ["check"], "when": "false", "message": "no ha"},
        "rollback": {"kind": "rollback", "target": "vpc"},
    }


def test_legacy_definition_still_valid():
    legacy = {
        "a": {"stack_name": "aws_vpc", "environment": "dev"},
        "b": {
            "stack_name": "aws_app",
            "environment": "pre",
            "needs": ["a"],
            "requiresApproval": True,
        },
    }
    assert validate(legacy, _stack_error) == []


def test_branching_definition_valid_and_round_trips():
    envs = _branching()
    envs["vpc"]["on_failure"] = ["rollback"]
    assert validate(envs, _stack_error) == []
    stored = WorkflowCreate(
        name="w", squad="s", definition={"environments": envs}
    ).stored_definition()
    assert stored["environments"]["vpc"]["position"] == {"x": 1.0, "y": 2.0}
    assert stored["environments"]["check"]["condition"]["op"] == "truthy"
    assert "kind" not in stored["environments"]["vpc"]  # defaults are not stored
    assert normalize(stored["environments"])["rollback"]["when"] == "failure"


@pytest.mark.parametrize(
    "patch, fragment",
    [
        ({"vpc": {"stack_name": "aws_vpc", "environment": "dev", "needs": ["app"]}}, "cycle"),
        ({"app": {"stack_name": "nope", "environment": "dev"}}, "does not exist"),
        ({"app": {"stack_name": "secret_stack", "environment": "dev"}}, "not available"),
        ({"app": {"stack_name": "aws_app"}}, "stack_name and environment"),
        (
            {"check": {"kind": "condition", "condition": {"node": "app", "output": "x"}}},
            "does not run before",
        ),
        ({"notify": {"kind": "notify", "when": "true", "needs": ["vpc"]}}, "upstream condition"),
        ({"rollback": {"kind": "rollback", "target": "check"}}, "target stack step"),
        (
            {
                "vpc": {
                    "stack_name": "aws_vpc",
                    "environment": "dev",
                    "variables": {"x": "${app.outputs.id}"},
                }
            },
            "variables read app",
        ),
        (
            {"app": {"stack_name": "aws_app", "environment": "dev", "needs": ["ghost"]}},
            "unknown node",
        ),
    ],
)
def test_invalid_definitions(patch, fragment):
    envs = {**_branching(), **patch}
    errors = validate(envs, _stack_error)
    assert any(fragment in e for e in errors), errors


def test_plan_nodes_carries_kind_and_reverses_on_destroy():
    rows = {r["key"]: r for r in plan_nodes(_branching(), "squad1", "apply", {})}
    assert rows["check"]["spec"]["kind"] == "condition"
    assert rows["app"]["spec"]["when"] == "true"
    assert rows["app"]["spec"]["squad"] == "squad1"
    destroy = {r["key"]: r for r in plan_nodes(_branching(), "squad1", "destroy", {})}
    assert destroy["vpc"]["needs"] == ["check"]
    assert destroy["check"]["spec"]["kind"] == "join"
    assert destroy["rollback"]["disabled"] is True
    approval = plan_nodes({"g": {"kind": "approval", "approvers": ["ana"]}}, "s", "apply", {})
    assert approval[0]["requires_approval"] is True


def test_evaluate_condition_ops_and_missing_output():
    outs = {"vpc": {"count": 3, "env": "Pro", "ha": "true"}}
    assert evaluate_condition({"node": "vpc", "output": "count", "op": "gt", "value": 2}, outs)
    assert evaluate_condition({"node": "vpc", "output": "env", "op": "eq", "value": "pro"}, outs)
    assert evaluate_condition({"node": "vpc", "output": "ha", "op": "truthy"}, outs)
    assert not evaluate_condition({"node": "vpc", "output": "gone", "op": "exists"}, outs)
    with pytest.raises(ValueError):
        evaluate_condition({"node": "vpc", "output": "gone", "op": "eq", "value": 1}, outs)


def test_retry_resets_node_and_descendants_only():
    nodes = {
        "a": ("SUCCESS", []),
        "b": ("FAILED", ["a"]),
        "c": ("BLOCKED", ["b"]),
        "rb": ("SUCCESS", ["b"]),
        "d": ("SUCCESS", ["a"]),
    }
    assert nodes_to_reset(nodes, "b") == {"b", "c", "rb"}
    with pytest.raises(ValueError):
        nodes_to_reset(nodes, "a")


def test_foreign_squad_steps_need_membership():
    from src.workflows.application.definition import squad_errors

    envs = {
        "own": {"stack_name": "aws_vpc", "environment": "dev"},
        "same": {"stack_name": "aws_vpc", "environment": "dev", "squad": "team"},
        "other": {"stack_name": "aws_vpc", "environment": "dev", "squad": "finance"},
    }
    member_of = {"team"}
    errors = squad_errors(envs, "team", lambda s: s in member_of)
    assert errors == ["other: not allowed to deploy as squad finance"]
    member_of.add("finance")
    assert squad_errors(envs, "team", lambda s: s in member_of) == []
