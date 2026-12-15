# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Normalise and validate a workflow definition (pure, no DB).

`normalize` produces the single graph both validation and the run builder use:
`on_failure` sugar is folded into the targets' `needs` + `when: failure`.
`validate` returns human-readable errors; an empty list means runnable."""

from collections.abc import Callable

from src.deploy.domain.output_refs import STEP_REF, sources

_BRANCH_WHEN = {"true", "false"}


def _node(raw: dict) -> dict:
    node = dict(raw)
    node["needs"] = list(node.get("needs") or [])
    node["kind"] = node.get("kind") or "stack"
    node["when"] = node.get("when") or "success"
    return node


def normalize(environments: dict) -> dict[str, dict]:
    """Copy of the node map with defaults filled and `on_failure` folded in."""
    nodes = {key: _node(raw or {}) for key, raw in (environments or {}).items()}
    for key, node in nodes.items():
        for handler in node.get("on_failure") or []:
            target = nodes.get(handler)
            if target is None:
                continue  # reported by validate()
            if key not in target["needs"]:
                target["needs"].append(key)
            target["when"] = "failure"
    return nodes


def _cycle(nodes: dict[str, dict]) -> bool:
    """Kahn's algorithm: True if the needs graph has a cycle."""
    indegree = {k: len([d for d in n["needs"] if d in nodes]) for k, n in nodes.items()}
    ready = [k for k, deg in indegree.items() if deg == 0]
    seen = 0
    while ready:
        current = ready.pop()
        seen += 1
        for key, node in nodes.items():
            if current in node["needs"]:
                indegree[key] -= 1
                if indegree[key] == 0:
                    ready.append(key)
    return seen != len(nodes)


def ancestors(nodes: dict[str, dict], key: str) -> set[str]:
    found: set[str] = set()
    stack = list(nodes.get(key, {}).get("needs", []))
    while stack:
        current = stack.pop()
        if current in found or current not in nodes:
            continue
        found.add(current)
        stack.extend(nodes[current]["needs"])
    return found


def _check_stack(key, node, nodes, stack_error) -> list[str]:
    if not node.get("stack_name") or not node.get("environment"):
        return [f"{key}: a stack step needs stack_name and environment"]
    problem = stack_error(node["stack_name"])
    before = ancestors(nodes, key)
    late = sorted(sources(node.get("variables") or {}, STEP_REF) - before)
    return ([f"{key}: {problem}"] if problem else []) + [
        f"{key}: variables read {step}'s outputs, which does not run before it" for step in late
    ]


def _check_condition(key, node, nodes, stack_error) -> list[str]:
    cond = node.get("condition") or {}
    if not cond.get("node") or not cond.get("output"):
        return [f"{key}: a condition needs node and output"]
    if cond["node"] not in ancestors(nodes, key):
        return [f"{key}: condition reads {cond['node']}, which does not run before it"]
    return []


def _check_rollback(key, node, nodes, stack_error) -> list[str]:
    target = nodes.get(node.get("target") or "")
    if target is None or target["kind"] != "stack":
        return [f"{key}: a rollback needs a target stack step"]
    return []


def _check_delay(key, node, nodes, stack_error) -> list[str]:
    return [] if node.get("delay_seconds") else [f"{key}: a delay needs delay_seconds"]


_KIND_CHECKS: dict[str, Callable] = {
    "stack": _check_stack,
    "condition": _check_condition,
    "rollback": _check_rollback,
    "delay": _check_delay,
}


def _check_edges(key: str, node: dict, nodes: dict) -> list[str]:
    errors = [f"{key}: needs unknown node {d}" for d in node["needs"] if d not in nodes]
    errors += [
        f"{key}: on_failure names unknown node {h}"
        for h in node.get("on_failure") or []
        if h not in nodes
    ]
    if node["when"] in ("failure", "always") and not node["needs"]:
        errors.append(f"{key}: when={node['when']} needs an upstream step")
    branch_sources = [d for d in node["needs"] if nodes.get(d, {}).get("kind") == "condition"]
    if node["when"] in _BRANCH_WHEN and not branch_sources:
        errors.append(f"{key}: when={node['when']} needs an upstream condition")
    return errors


def validate(environments: dict, stack_error: Callable[[str], str | None]) -> list[str]:
    """Errors in the definition. `stack_error(name)` says why a stack can't be
    used by the caller (missing / not visible) or returns None."""
    nodes = normalize(environments)
    if not nodes:
        return ["the workflow has no steps"]
    errors: list[str] = []
    for key, node in nodes.items():
        errors += _check_edges(key, node, nodes)
        check = _KIND_CHECKS.get(node["kind"])
        errors += check(key, node, nodes, stack_error) if check else []
    if _cycle(nodes):
        errors.append("the steps form a cycle; a workflow must be a DAG")
    return errors


def squad_errors(environments: dict, own_squad: str, may_use: Callable[[str], bool]) -> list[str]:
    """A step may deploy as another squad (using its cloud credentials) only if
    the caller may act in that squad. Checked on save and again on every run,
    since rights can change after a definition is stored."""
    return [
        f"{key}: not allowed to deploy as squad {node['squad']}"
        for key, node in (environments or {}).items()
        if (node or {}).get("squad") and node["squad"] != own_squad and not may_use(node["squad"])
    ]
