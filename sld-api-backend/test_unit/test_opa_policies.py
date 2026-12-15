# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""OPA policies: package binding, fail-closed decisions, and the v2 routes."""

import uuid

import pytest

from src.opa_policies.application.engine_sync import (
    _decision,
    bundle_of,
    checked,
    decide,
    push_bundle,
    try_draft,
)
from src.opa_policies.domain.rego import assert_safe_ast, bind
from src.opa_policies.domain.verdict import PolicyUnavailableError, verdict_of
from src.shared_kernel.domain.errors import ValidationFailedError

WS = uuid.UUID("11111111-1111-1111-1111-111111111111")
OTHER = uuid.UUID("22222222-2222-2222-2222-222222222222")


class FakeOpa:
    """The serving engine: holds modules, answers a canned decision for WS."""

    def __init__(self, answer=None, down=False):
        self.modules, self.answer, self.down = {}, answer or {}, down

    def _alive(self):
        if self.down:
            raise PolicyUnavailableError("down")

    def push(self, module):
        self._alive()
        self.modules[module.module_id] = module

    def remove(self, module_id):
        self.modules.pop(module_id, None)

    def module_ids(self, prefix):
        return [m for m in self.modules if m.startswith(prefix)]

    def query(self, path, document):
        self._alive()
        decision = self.modules.get(f"ws_{WS.hex}/decision")
        version = decision.rego.split('"')[1] if decision else None
        if path.endswith(".version"):
            return version
        return {**self.answer, "version": version} if decision else None


class FakeChecker:
    def __init__(self, ast=None):
        self.ast = ast or {"rules": []}

    def ast_of(self, rego):
        return self.ast

    def evaluate(self, rego, query, document):
        return {"deny": ["draft says no"]}


class Policy:
    def __init__(self, rego="deny contains 1 if false", enabled=True, version=1):
        self.id, self.rego, self.enabled, self.version = uuid.uuid4(), rego, enabled, version


def test_the_package_is_always_the_workspaces_own():
    bound = bind(f"sld.ws_{WS.hex}.p_1", "package anything.else\n\ndeny contains 1 if false")
    assert bound.startswith(f"package sld.ws_{WS.hex}.p_1\n") and "anything.else" not in bound


def _ref(*parts):
    head, *rest = parts
    return {"type": "ref", "value": [{"type": "var", "value": head}]
            + [{"type": "string", "value": p} for p in rest]}  # fmt: skip


@pytest.mark.parametrize(
    "term",
    [
        _ref("data", "sld", f"ws_{OTHER.hex}", "p_1"),
        _ref("data", "sld"),
        {"type": "var", "value": "data"},
        {"type": "ref", "value": [{"type": "var", "value": "data"}, {"type": "var", "value": "k"}]},
        _ref("http", "send"),
        _ref("net", "lookup_ip_addr"),
        _ref("opa", "runtime"),
        _ref("trace"),
    ],
)
def test_the_ast_walk_refuses_foreign_data_and_network_builtins(term):
    ast = {"rules": [{"body": [{"terms": [_ref("eq"), {"type": "var", "value": "x"}, term]}]}]}
    with pytest.raises(ValidationFailedError):
        assert_safe_ast(WS, ast)


def test_the_ast_walk_lets_own_data_and_input_through():
    own = _ref("data", "sld", f"ws_{WS.hex}", "p_1", "allowed")
    assert_safe_ast(WS, {"rules": [{"body": [{"terms": [own, _ref("input", "data")]}]}]})


def test_the_verdict_reads_the_decision_rule_set():
    verdict = verdict_of({"version": "v", "deny": ["b", "a"], "require_plan_json": True})
    assert verdict.denies == ("a", "b") and verdict.require_plan_json


def test_no_enabled_policy_needs_no_engine():
    assert decide(None, bundle_of(WS, [Policy(enabled=False)]), {}).allowed


def test_policies_without_an_engine_or_with_it_down_fail_closed():
    bundle = bundle_of(WS, [Policy()])
    with pytest.raises(PolicyUnavailableError):
        decide(None, bundle, {})
    with pytest.raises(PolicyUnavailableError):
        decide(FakeOpa(down=True), bundle, {})


def test_a_restarted_engine_gets_the_bundle_again_before_deciding():
    engine = FakeOpa(answer={"deny": ["no"]})
    bundle = bundle_of(WS, [Policy()])
    assert decide(engine, bundle, {}).denies == ("no",)
    engine.modules.clear()  # OPA restarted: nothing held
    assert decide(engine, bundle, {}).denies == ("no",)
    assert any("/p_" in m for m in engine.modules)


def test_a_sync_drops_every_stale_module_of_the_workspace():
    engine = FakeOpa()
    for leftover in ("check_1", "draft_2", "p_gone"):
        engine.modules[f"ws_{WS.hex}/{leftover}"] = None
    policy = Policy()
    push_bundle(engine, bundle_of(WS, [policy]))
    assert sorted(engine.modules) == sorted(
        [f"ws_{WS.hex}/decision", f"ws_{WS.hex}/p_{policy.id.hex}_v1"]
    )


class LoggingOpa(FakeOpa):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.calls = []

    def push(self, module):
        self.calls.append(("push", module.module_id.rsplit("/", 1)[1]))
        super().push(module)

    def remove(self, module_id):
        self.calls.append(("remove", module_id.rsplit("/", 1)[1]))
        super().remove(module_id)


def test_each_policy_version_is_its_own_module_and_the_decision_goes_last():
    engine, policy = LoggingOpa(), Policy()
    push_bundle(engine, bundle_of(WS, [policy]))
    policy.version = 2
    engine.calls.clear()
    push_bundle(engine, bundle_of(WS, [policy]))
    hex_ = policy.id.hex
    assert engine.calls == [
        ("push", f"p_{hex_}_v2"),
        ("remove", f"p_{hex_}_v1"),
        ("push", "decision"),
    ]


def test_a_decision_naming_a_package_opa_lost_fails_closed():
    bundle = bundle_of(WS, [Policy()])
    engine = FakeOpa(answer={"deny": [], "missing": [bundle.modules[0].package]})
    with pytest.raises(PolicyUnavailableError, match="lost"):
        decide(engine, bundle, {})


def test_the_decision_names_only_the_bundles_policies():
    policy = Policy()
    rego = _decision(bundle_of(WS, [policy])).rego
    package = f"sld.ws_{WS.hex}.p_{policy.id.hex}_v1"
    assert f"data.{package}.deny" in rego and "draft" not in rego
    assert f'missing contains "{package}" if not data.{package}' in rego


def test_vetting_and_drafts_never_touch_the_serving_engine():
    engine = FakeOpa()
    assert try_draft(FakeChecker(), WS, "deny contains 1 if true", {}).denies == ("draft says no",)
    foreign = {"rules": [{"body": [{"terms": [_ref("data", "sld", f"ws_{OTHER.hex}")]}]}]}
    with pytest.raises(ValidationFailedError):
        checked(FakeChecker(foreign), WS, "x := 1")
    assert engine.modules == {}


def test_draft_evaluations_are_rate_limited_per_workspace():
    from fastapi import HTTPException

    from src.opa_policies.infrastructure.http import routes

    ws = uuid.uuid4()
    for _ in range(routes.DRAFTS_PER_MINUTE):
        routes._throttle_drafts(ws)
    with pytest.raises(HTTPException) as refused:
        routes._throttle_drafts(ws)
    assert refused.value.status_code == 429
    routes._throttle_drafts(uuid.uuid4())  # another workspace is not held back


def test_the_cli_caps_rego_and_input_before_running_anything(monkeypatch):
    from src.opa_policies.infrastructure import opa_cli

    ran = []
    monkeypatch.setattr(opa_cli.subprocess, "run", lambda *a, **k: ran.append(k))
    cli = opa_cli.OpaCli("opa")
    with pytest.raises(ValidationFailedError) as big_rego:
        cli._with_module("x" * (opa_cli.MAX_REGO + 1), ["check"])
    with pytest.raises(ValidationFailedError) as big_input:
        cli.__dict__["capabilities"] = "/caps.json"
        cli.evaluate("x := 1", "q", {"a": "x" * opa_cli.MAX_INPUT})
    assert big_rego.value.code == "REGO_TOO_LARGE" and big_input.value.code == "INPUT_TOO_LARGE"
    assert ran == []


def test_the_cli_runs_confined_with_an_empty_environment(monkeypatch):
    from src.opa_policies.infrastructure import opa_cli

    seen = {}
    monkeypatch.setattr(opa_cli.subprocess, "run", lambda *a, **k: seen.update(k))
    opa_cli.OpaCli("opa")._run(["version"])
    assert seen["env"] == {} and seen["preexec_fn"] is opa_cli.confine
    assert set(opa_cli.LIMITS) == {
        opa_cli.resource.RLIMIT_AS,
        opa_cli.resource.RLIMIT_CPU,
        opa_cli.resource.RLIMIT_NOFILE,
    }
