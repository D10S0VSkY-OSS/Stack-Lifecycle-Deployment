# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The last policy decision kept on a deployment: what the web shows next to it.

Admission records every judged dispatch (allowed too, so an old denial clears); the
plan gate's refusals come back as the failed task's message and are parsed here.
"""

from src.shared_kernel.domain.clock import utc_iso, utc_now

ALLOWED, DENIED, UNAVAILABLE, TAMPERED = "allowed", "denied", "unavailable", "tampered"
ADMISSION, PLAN = "admission", "plan"
# The worker's refusal prefixes (sld-worker policy_gate.py, saved_plan.py and
# provider_allowlist.py).
REFUSALS = {
    "POLICY_DENIED": DENIED,
    "POLICY_UNAVAILABLE": UNAVAILABLE,
    "PLAN_TAMPERED": TAMPERED,
    "PROVIDER_NOT_ALLOWED": DENIED,
}
MAX_REASONS, MAX_REASON = 20, 500


def decision_record(
    outcome: str, reasons, version: str, phase: str, task_id: str = "", at: str = ""
) -> dict:
    return {
        "decision": outcome,
        "reasons": [str(r)[:MAX_REASON] for r in list(reasons)[:MAX_REASONS]],
        "policy_version": version,
        "phase": phase,
        "task_id": task_id,
        "decided_at": at or utc_iso(utc_now()),
    }


def gate_refusal(message: str) -> tuple[str, list[str]] | None:
    """(outcome, reasons) of a plan-gate refusal message, None for any other failure."""
    code, _, rest = str(message).partition(": ")
    outcome = REFUSALS.get(code.strip())
    if outcome is None:
        return None
    reasons = rest.split("; ") if outcome == DENIED else [rest]
    return outcome, [reason for reason in reasons if reason]
