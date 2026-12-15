# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Apply-gate policy: decide whether an apply may proceed given the stack's
security findings and the squad's cost vs budget.

Controlled by the `SLD_APPLY_GATE` setting (off | warn | enforce). Only `enforce`
blocks, and a caller who may approve deployments at the target always overrides it.
Best-effort: a check that cannot be made is skipped (it fails open).
"""

import json
from typing import Protocol

from src.shared_kernel.domain.errors import ConflictError


class ApplyGate(Protocol):
    def enforced(self) -> bool: ...

    def scan_summary(self, stack_name: str) -> str | None:
        """The stack's latest successful IaC scan, as JSON text."""

    def budget_of(self, squad: str) -> float | None: ...

    def costs_of(self, squad: str) -> list:
        """The cost estimate of each of the squad's deployments."""


def check_apply_gate(gate: ApplyGate, stack_name: str, squad: str, can_override: bool) -> None:
    """An enforced gate blocks an apply with findings or over budget (409)."""
    if not gate.enforced() or can_override:
        return
    violations = [*_findings(gate, stack_name), *_overspend(gate, squad)]
    if violations:
        raise ConflictError(
            "Apply blocked by policy — "
            + "; ".join(violations)
            + ". An Infrastructure-role user can override."
        )


def _findings(gate: ApplyGate, stack_name: str) -> list[str]:
    try:
        summary = gate.scan_summary(stack_name)
        severity = ((json.loads(summary) if summary else None) or {}).get("severity", {}) or {}
        found = (severity.get("critical", 0) or 0) + (severity.get("high", 0) or 0)
    except Exception:
        return []
    if found <= 0:
        return []
    return [f"{found} critical/high security finding(s) in the latest scan of '{stack_name}'"]


def _overspend(gate: ApplyGate, squad: str) -> list[str]:
    try:
        budget = gate.budget_of(squad)
        if not budget:
            return []
        monthly = [c.get("monthly") for c in gate.costs_of(squad) if isinstance(c, dict)]
        spend = sum((m for m in monthly if isinstance(m, (int, float))), 0.0)
        if spend <= budget:
            return []
    except Exception:
        return []
    return [f"squad '{squad}' estimated spend ${spend:.2f}/mo exceeds its budget ${budget:.2f}/mo"]
