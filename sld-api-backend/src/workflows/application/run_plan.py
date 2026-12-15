# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Turn a stored definition into the run's node rows (pure, no DB)."""

from src.workflows.application.definition import normalize
from src.workflows.application.engine import interpolate_disabled

# Copied into each run node's `spec` so the engine and the run view see them.
_SPEC_FIELDS = (
    "kind",
    "when",
    "variables",
    "approvers",
    "condition",
    "target",
    "delay_seconds",
    "message",
    "stage",
    "position",
)


def _reverse_needs(nodes: dict[str, dict]) -> dict[str, list[str]]:
    """Destroy tears down dependents before what they depend on."""
    dependents: dict[str, list[str]] = {k: [] for k in nodes}
    for key, node in nodes.items():
        for up in node["needs"]:
            if up in dependents:
                dependents[up].append(key)
    return dependents


def _for_destroy(node: dict) -> dict:
    """In a destroy run every branch is walked: conditions become pass-through
    steps and failure handlers (rollbacks) are switched off."""
    handler = node["when"] == "failure" or node["kind"] == "rollback"
    kind = "join" if node["kind"] == "condition" else node["kind"]
    return {**node, "kind": kind, "when": "success", "disabled": handler or node.get("disabled")}


def plan_nodes(environments: dict, squad: str, action: str, run_vars: dict) -> list[dict]:
    """Keyword arguments for `crud.create_node`, one per definition node."""
    nodes = normalize(environments)
    reverse = action == "destroy"
    dependents = _reverse_needs(nodes) if reverse else {}
    rows = []
    for key, raw in nodes.items():
        node = _for_destroy(raw) if reverse else raw
        spec = {field: node[field] for field in _SPEC_FIELDS if node.get(field) is not None}
        spec.update(
            name=node.get("name") or key,
            stack_name=node.get("stack_name"),
            environment=node.get("environment"),
            squad=node.get("squad") or squad,
        )
        rows.append(
            {
                "key": key,
                "name": node.get("name") or key,
                "status": "PENDING",
                "needs": dependents[key] if reverse else node["needs"],
                "spec": spec,
                "requires_approval": bool(node.get("requiresApproval"))
                or node["kind"] == "approval",
                "disabled": interpolate_disabled(node.get("disabled", False), run_vars),
            }
        )
    return rows
