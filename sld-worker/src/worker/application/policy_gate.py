# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The plan gate: the workspace's OPA policies on the plan, between plan and apply.

A deploy whose payload carries `policy_gate` (the bundle version the API judged it
with at admission) is applied only if OPA still holds that version and no policy
denies the plan. OPA unreachable, a different or missing version, or a policy
that requires the plan as JSON when the engine gave none: apply refused.
The API never pushes from here; it re-pushes on its next decision.
"""

import os
from collections.abc import Callable

import requests

NEEDS_PLAN = "a policy requires the plan as JSON, and this engine gives none"


class PolicyRefused(RuntimeError):
    """Apply refused by the plan gate; the message is the reason shown on the task."""


Gate = Callable[[dict], None]  # the plan-phase input; raises PolicyRefused


def plan_input(params, plan: dict | None) -> dict:
    return {
        "phase": "plan",
        "deployment": {
            "name": params.name,
            "stack": params.stack_name,
            "iac_type": params.iac_type,
            "project": params.squad,
            "project_id": params.project_id,
            "environment": params.environment,
            "environment_id": params.environment_id,
            "account": params.cloud_account_id,
            "action": "apply",
        },
        "actor": {"username": params.user},
        "plan": plan,
        "_version": params.policy_gate,
        "_workspace": params.workspace_id,
    }


def judge(result: object, version: str, has_plan: bool) -> None:
    """Raise PolicyRefused unless OPA's answer holds `version` and denies nothing."""
    decision = result if isinstance(result, dict) else {}
    if decision.get("version") != version:
        raise PolicyRefused("POLICY_UNAVAILABLE: the policy engine does not hold the policies")
    if decision.get("missing"):  # another replica removed a package the decision names
        raise PolicyRefused("POLICY_UNAVAILABLE: the policy engine lost some policies")
    denies = sorted({str(message) for message in decision.get("deny") or ()})
    if not has_plan and decision.get("require_plan_json") is True:
        denies.append(NEEDS_PLAN)
    if denies:
        raise PolicyRefused("POLICY_DENIED: " + "; ".join(denies))


def opa_gate(document: dict, url: str | None = None, timeout: float | None = None) -> None:
    """Ask OPA (SLD_OPA_URL) itself: the inline runner and the container dispatcher."""
    url = url or os.getenv("SLD_OPA_URL", "")
    version, workspace = document.pop("_version"), document.pop("_workspace")
    if not url:
        raise PolicyRefused("POLICY_UNAVAILABLE: no policy engine configured (SLD_OPA_URL)")
    # The API's one decision rule set for the workspace (engine_sync._decision).
    path = f"{url.rstrip('/')}/v1/data/sld/decision/ws_{workspace.replace('-', '')}"
    try:
        answer = requests.post(
            path,
            json={"input": document},
            timeout=timeout or float(os.getenv("SLD_OPA_TIMEOUT", "5")),
        )
        answer.raise_for_status()
        result = answer.json().get("result")
    except (requests.RequestException, ValueError) as error:
        raise PolicyRefused("POLICY_UNAVAILABLE: the policy engine does not answer") from error
    judge(result, version, document["plan"] is not None)
