# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Run a governance/cost policy: compile it, record a run, enqueue the worker.
Reused by the API endpoint and by the v2 scheduler (internal 'custodian' action)."""

from typing import Protocol

from src.policies.application.templates import compile_policy, get_template
from src.policies.domain.params import decode_params
from src.scans.application.availability import require_scan_worker


class PolicyRunner(Protocol):
    """The stored policies and their runs, and the worker that executes them."""

    def policy(self, policy_id: int): ...

    def check_account(self, policy) -> None:
        """NotFoundError or NoCloudAccountError unless its account serves its project."""

    def open_run(self, policy, username: str):
        """A PENDING run, committed before the job is sent."""

    def send(self, policy, run, compiled: dict) -> None: ...


def run_policy_now(runner: PolicyRunner, policy_id: int, username: str) -> int:
    """Enqueue a run of the policy and return the new policy_run id.

    Raises ValueError for an unknown policy/template, or if the policy has no
    cloud account. Enforce-mode capability is checked by the caller (the API
    endpoint); scheduled runs use whatever mode the policy was saved with.
    """
    require_scan_worker()
    p = runner.policy(policy_id)
    if p is None:
        raise ValueError(f"policy {policy_id} not found")
    t = get_template(p.template_key)
    if t is None:
        raise ValueError(f"unknown template {p.template_key}")
    if not p.account_id:
        raise ValueError("policy has no cloud account to run against")
    runner.check_account(p)  # at dispatch too
    run = runner.open_run(p, username)
    compiled = compile_policy(
        p.template_key, decode_params(p.params), p.mode, name=f"{p.template_key}-{p.id}"
    )
    runner.send(p, run, compiled)
    return run.id
