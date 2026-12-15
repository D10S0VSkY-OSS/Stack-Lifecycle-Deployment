# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Powering a deployment off and on without destroying it.

Only the types below are touched, each by its own worker adapter; everything else in
the state is reported as unsupported and left alone. The worker keeps the same table
(sld-worker/src/worker/providers/power).
"""

import json
from dataclasses import dataclass

POWER_ACTIONS = frozenset({"power_off", "power_on"})
ON, OFF, PARTIAL, UNKNOWN = "on", "off", "partial", "unknown"
POWER_STATUSES = frozenset({ON, OFF, PARTIAL, UNKNOWN})
# Drift checks skip a deployment in these states: scaled-to-zero capacity is not drift.
POWERED_DOWN = frozenset({OFF, PARTIAL})

# terraform type -> what powering off does to it
EFFECTS = {
    "aws_instance": "stop",
    "aws_db_instance": "stop",
    "aws_rds_cluster": "stop",
    "aws_autoscaling_group": "scale_to_zero",
    "aws_ecs_service": "scale_to_zero",
    "aws_eks_node_group": "scale_to_zero",
}


@dataclass(frozen=True)
class PowerTarget:
    address: str
    type: str
    id: str
    effect: str  # stop | scale_to_zero | unsupported


def _cluster_member(kind: str, attributes: dict) -> bool:
    """An Aurora instance stops with its cluster, never on its own."""
    return kind == "aws_db_instance" and bool(attributes.get("cluster_identifier"))


def _effect(kind: str, attributes: dict) -> str:
    if _cluster_member(kind, attributes):
        return "unsupported"
    return EFFECTS.get(kind, "unsupported")


def _address(row: dict, instance: dict) -> str:
    """terraform's own address: module.m.aws_instance.web["a"]."""
    prefix = f"{row['module']}." if row.get("module") else ""
    base = f"{prefix}{row.get('type')}.{row.get('name')}"
    key = instance.get("index_key")
    return base if key is None else f"{base}[{json.dumps(key)}]"


def _instances(state: dict | None) -> list[tuple[dict, dict]]:
    rows = [r for r in (state or {}).get("resources") or [] if isinstance(r, dict)]
    managed = [r for r in rows if r.get("mode") != "data"]
    return [(row, instance) for row in managed for instance in row.get("instances") or []]


def _target(row: dict, instance: dict) -> PowerTarget:
    attributes = instance.get("attributes") or {}
    kind = str(row.get("type", ""))
    ident = str(attributes.get("id") or attributes.get("arn") or "")
    return PowerTarget(_address(row, instance), kind, ident, _effect(kind, attributes))


def targets_of(state: dict | None) -> list[PowerTarget]:
    """Every managed resource instance of a terraform state, with what power does to it."""
    return [_target(row, instance) for row, instance in _instances(state)]


def merge_saved(saved: dict | None, learned: dict | None) -> dict:
    """Capacities read live at power off win; a reading of an already-off resource is
    never reported by the worker, so a second power off cannot overwrite them with 0."""
    return {**(saved or {}), **(learned or {})}
