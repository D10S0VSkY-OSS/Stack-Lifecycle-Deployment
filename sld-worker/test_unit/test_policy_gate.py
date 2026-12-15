# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The plan gate: apply only when OPA holds the judged policies and denies nothing."""

import os
from types import SimpleNamespace

import pytest
import requests

from src.worker.application import jobs, policy_gate
from src.worker.application.policy_gate import PolicyRefused, judge, opa_gate

WS = "11111111-1111-1111-1111-111111111111"


def _document(plan=None, version="v1"):
    params = SimpleNamespace(
        name="d", stack_name="s", iac_type="terraform", squad="p", project_id="", environment="e",
        environment_id="", cloud_account_id="", user="u", policy_gate=version, workspace_id=WS,
    )  # fmt: skip
    return policy_gate.plan_input(params, plan)


@pytest.mark.parametrize(
    ("result", "has_plan", "reason"),
    [
        ({"version": "v1", "deny": ["public bucket"]}, True, "POLICY_DENIED"),
        ({"version": "v0", "deny": []}, True, "POLICY_UNAVAILABLE"),  # another bundle
        ({"version": "v1", "deny": [], "missing": ["sld.ws_1.p_2_v3"]}, True, "POLICY_UNAVAILABLE"),
        (None, True, "POLICY_UNAVAILABLE"),  # OPA restarted, nothing held
        ({"version": "v1", "require_plan_json": True}, False, "POLICY_DENIED"),
    ],
)
def test_the_gate_refuses(result, has_plan, reason):
    with pytest.raises(PolicyRefused, match=reason):
        judge(result, "v1", has_plan)


def test_the_gate_lets_a_clean_plan_through():
    judge({"version": "v1", "deny": [], "require_plan_json": True}, "v1", True)


def test_opa_unreachable_or_unconfigured_refuses(monkeypatch):
    def down(*_a, **_k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(policy_gate.requests, "post", down)
    with pytest.raises(PolicyRefused, match="POLICY_UNAVAILABLE"):
        opa_gate(_document(), url="http://opa:8181")
    monkeypatch.delenv("SLD_OPA_URL", raising=False)
    with pytest.raises(PolicyRefused, match="POLICY_UNAVAILABLE"):
        opa_gate(_document())


class _Pipeline:
    def __init__(self, refuse):
        self.refuse, self.applied = refuse, False

    def __getattr__(self, name):
        return lambda *a, **k: {}

    def check_policies(self):
        if self.refuse:
            raise PolicyRefused("POLICY_DENIED: no")

    def execute_apply(self):
        self.applied = True
        return {}


def test_nothing_is_applied_after_a_refusal():
    refused, allowed = _Pipeline(True), _Pipeline(False)
    with pytest.raises(PolicyRefused):
        jobs.deploy(refused, lambda *a: None)
    jobs.deploy(allowed, lambda *a: None)
    assert not refused.applied and allowed.applied


@pytest.mark.skipif(not os.getenv("SLD_TEST_OPA_URL"), reason="needs a running OPA")
def test_against_a_real_opa():
    url, hex_ = os.environ["SLD_TEST_OPA_URL"], WS.replace("-", "")
    rule = f'package sld.decision.ws_{hex_}\n\nversion := "v1"\n\ndeny contains "public" if input.plan.public\n'
    for module_id, rego in ((f"ws_{hex_}/decision", rule),):
        requests.put(f"{url}/v1/policies/{module_id}", data=rego, timeout=5).raise_for_status()
    try:
        opa_gate(_document({"public": False}), url=url)
        with pytest.raises(PolicyRefused, match="public"):
            opa_gate(_document({"public": True}), url=url)
        with pytest.raises(PolicyRefused, match="POLICY_UNAVAILABLE"):
            opa_gate(_document({"public": False}, version="v2"), url=url)
    finally:
        for module_id in (f"ws_{hex_}/decision",):
            requests.delete(f"{url}/v1/policies/{module_id}", timeout=5)
