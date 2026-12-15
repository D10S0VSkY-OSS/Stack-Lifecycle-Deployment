# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Admission: the workspace's policies on a deployment before its job is queued.

Deploy and plan jobs (create, update, re-plan) are judged; destroy, drift and
import are not, so a policy never traps an existing deployment. A deploy (it
applies) is refused when OPA cannot answer; a plan goes on without a verdict.
A deploy leaves with the bundle version, so the worker's plan gate checks that
OPA still holds the same policies.
"""

import re
from dataclasses import dataclass

from src.opa_policies.application.engine_sync import bundle_of, decide
from src.opa_policies.domain.verdict import Bundle, PolicyUnavailableError, Verdict

SENSITIVE = re.compile(r"pass|secret|token|key|credential|private|cert", re.IGNORECASE)
MASK = "***"


@dataclass(frozen=True)
class Admission:
    verdict: Verdict
    gate_version: str  # "" = no plan gate
    judged: bool = True  # False: a plan went on without a verdict (OPA unavailable)


def masked(variables: dict | None) -> dict:
    return {k: MASK if SENSITIVE.search(k) else v for k, v in (variables or {}).items()}


def admission_input(params, action: str) -> dict:
    return {
        "phase": "admission",
        "deployment": {
            "name": params.name,
            "stack": params.stack_name,
            "iac_type": params.iac_type,
            "project": params.squad,
            "project_id": params.project_id,
            "environment": params.environment,
            "environment_id": params.environment_id,
            "account": params.cloud_account_id,
            "action": action,
        },
        "variables": masked(params.variables),
        "actor": {"username": params.user},
    }


def admit(engine, bundle: Bundle, params, action: str, applies: bool) -> Admission:
    """The verdict; PolicyUnavailableError only for a job that applies."""
    try:
        verdict = decide(engine, bundle, admission_input(params, action))
    except PolicyUnavailableError:
        if applies:
            raise
        return Admission(Verdict(), "", judged=False)
    return Admission(verdict, bundle.version if applies else "")


def workspace_bundle(repo) -> Bundle:
    return bundle_of(repo.workspace_id, repo.enabled())
