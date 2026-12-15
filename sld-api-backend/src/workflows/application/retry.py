# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Which nodes a retry resets (pure)."""

from src.workflows.domain.states import NODE_BLOCKED, NODE_FAILED, NODE_RUNNING

_RETRYABLE = {NODE_FAILED, NODE_BLOCKED}


def nodes_to_reset(nodes: dict[str, tuple[str, list]], key: str) -> set[str]:
    """The node and every descendant that is not in flight.

    `nodes` maps key -> (status, needs). Raises ValueError when the node is
    unknown or did not fail."""
    if key not in nodes:
        raise ValueError(f"unknown node {key}")
    if nodes[key][0] not in _RETRYABLE:
        raise ValueError("only a failed or blocked step can be retried")
    reset, frontier = {key}, [key]
    while frontier:
        current = frontier.pop()
        for child, (status, needs) in nodes.items():
            if current in needs and child not in reset and status != NODE_RUNNING:
                reset.add(child)
                frontier.append(child)
    return reset
