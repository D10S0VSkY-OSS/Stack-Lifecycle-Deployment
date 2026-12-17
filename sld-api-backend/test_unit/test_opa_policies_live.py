# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The v2 policy routes and the built-in examples against a real OPA (SLD_TEST_OPA_URL)."""

import os
import uuid

import pytest

from src.opa_policies.application.engine_sync import bundle_of, checked, decide
from src.opa_policies.domain.examples import EXAMPLES
from src.opa_policies.infrastructure.opa_cli import OpaCli
from src.opa_policies.infrastructure.opa_client import OpaClient
from src.shared_kernel.domain.errors import ValidationFailedError

URL, BIN = os.getenv("SLD_TEST_OPA_URL", ""), os.getenv("SLD_TEST_OPA_BIN", "")
pytestmark = pytest.mark.skipif(
    not URL or not BIN, reason="set SLD_TEST_OPA_URL (a running OPA) and SLD_TEST_OPA_BIN (its CLI)"
)


OTHER = uuid.UUID(int=1).hex  # fixed: it is part of the test names, which xdist compares
DIFFERENTIAL = [
    f"x := data.sld.ws_{OTHER}.p_1.deny",
    f'x := data.sld["ws_{OTHER}"]',
    'x := data.sld["ws_\u200b' + OTHER + '"]',
    "x := data",
    'x := data ["sld"]',
    f"x := data # comment\n.sld.ws_{OTHER}.p",
    f"import data.sld.ws_{OTHER} as o\n\nx := o.p_1",
    f"y := 1 if {{\n\tinput.a with data.sld.ws_{OTHER}.q as 1\n}}",
    'k := "sld"\n\nx := data[k]',
    'x := http.send({"method": "get", "url": "http://api-backend:8000"})',
    'x := net.lookup_ip_addr("api-backend")',
    "x := opa.runtime()",
    'x := trace("t")',
    'x := io.jwt.decode("a.b.c")',
]


@pytest.mark.parametrize("rego", DIFFERENTIAL)
def test_opa_s_own_ast_refuses_what_a_regex_would_miss(rego):
    with pytest.raises(ValidationFailedError):
        checked(OpaCli(BIN), uuid.uuid4(), rego)


def test_own_data_input_named_data_and_the_examples_pass():
    ws = uuid.uuid4()
    checked(OpaCli(BIN), ws, f"x := data.sld.ws_{ws.hex}.meta.version\ny := input.data.region")
    for _description, rego in EXAMPLES.values():
        checked(OpaCli(BIN), ws, rego)


class Policy:
    def __init__(self, rego, version=1):
        self.id, self.rego, self.enabled, self.version = uuid.uuid4(), rego, True, version


def _verdict(workspace, rego, document):
    return decide(OpaClient(URL), bundle_of(workspace, [Policy(rego)]), document)


def test_allowed_regions():
    rego, ws = EXAMPLES["allowed-regions"][1], uuid.uuid4()
    ok = {"phase": "admission", "variables": {"region": "eu-west-1"}}
    bad = {"phase": "admission", "variables": {"region": "ap-south-1"}}
    assert _verdict(ws, rego, ok).allowed
    assert "ap-south-1" in _verdict(ws, rego, bad).denies[0]


def test_deny_public_s3_and_required_tags():
    ws = uuid.uuid4()
    change = {"actions": ["create"], "after": {"acl": "public-read", "tags": {}}}
    plan = {
        "resource_changes": [
            {"address": "aws_s3_bucket.b", "type": "aws_s3_bucket", "change": change}
        ]
    }
    document = {"phase": "plan", "plan": plan}
    s3 = _verdict(ws, EXAMPLES["deny-public-s3"][1], document)
    assert s3.require_plan_json and "public" in s3.denies[0]
    tags = _verdict(uuid.uuid4(), EXAMPLES["required-tags"][1], document)
    assert "owner" in tags.denies[0]


def test_crud_compiles_first_and_versions_changes(acme, v2_client, sqlite_db):
    mounted = next(r.app for r in v2_client.app.routes if getattr(r, "path", "") == "/api/v2")
    mounted.state.opa, mounted.state.opa_checker = OpaClient(URL), OpaCli(BIN)
    call = acme["call"]
    bad = call("alice", "POST", "/opa-policies", {"name": "broken", "rego": "deny contains if {"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "REGO_INVALID"
    rego = EXAMPLES["allowed-regions"][1]
    made = call("alice", "POST", "/opa-policies", {"name": "regions", "rego": rego})
    assert made.status_code == 201
    assert call("alice", "GET", "/opa-policies").json()["items"][0]["name"] == "regions"
    sample = {"phase": "admission", "variables": {"region": "sa-east-1"}}
    tried = call("alice", "POST", "/opa-policy-evaluations", {"rego": rego, "input": sample})
    assert tried.json()["allowed"] is False
    changed = call(
        "alice",
        "PUT",
        f"/opa-policies/{made.json()['id']}",
        {"name": "regions", "rego": rego, "enabled": False},
    )
    assert changed.json()["version"] == 2
    assert call("alice", "DELETE", f"/opa-policies/{made.json()['id']}").status_code == 204


def test_a_refused_policy_leaves_nothing_in_the_serving_opa(acme, v2_client):
    import httpx

    mounted = next(r.app for r in v2_client.app.routes if getattr(r, "path", "") == "/api/v2")
    mounted.state.opa, mounted.state.opa_checker = OpaClient(URL), OpaCli(BIN)
    before = {p["id"] for p in httpx.get(f"{URL}/v1/policies").json()["result"]}
    for rego in DIFFERENTIAL[:4]:
        refused = acme["call"]("alice", "POST", "/opa-policies", {"name": "evil", "rego": rego})
        assert refused.status_code == 422
    sample = {"rego": DIFFERENTIAL[0], "input": {}}
    assert acme["call"]("alice", "POST", "/opa-policy-evaluations", sample).status_code == 422
    after = {p["id"] for p in httpx.get(f"{URL}/v1/policies").json()["result"]}
    assert after == before


def test_a_replica_whose_policy_version_was_removed_fails_closed():
    from src.opa_policies.application.engine_sync import _decision, push_bundle
    from src.opa_policies.domain.verdict import PolicyUnavailableError

    ws, engine = uuid.uuid4(), OpaClient(URL)
    old = Policy('deny contains "old" if true')
    new = Policy('deny contains "new" if true', version=2)
    new.id = old.id
    stale_bundle, fresh_bundle = bundle_of(ws, [old]), bundle_of(ws, [new])
    try:
        push_bundle(engine, stale_bundle)
        push_bundle(engine, fresh_bundle)  # another replica: v1 module removed
        engine.push(_decision(stale_bundle))  # the first replica's decision lands last
        with pytest.raises(PolicyUnavailableError, match="lost"):
            decide(engine, stale_bundle, {})  # its version is held, its package is not
        assert decide(engine, fresh_bundle, {}).denies == ("new",)
    finally:
        for module_id in engine.module_ids(f"ws_{ws.hex}/"):
            engine.remove(module_id)


def test_the_confined_cli_still_evaluates():
    from src.opa_policies.application.engine_sync import try_draft

    ws = uuid.uuid4()
    assert try_draft(OpaCli(BIN), ws, 'deny contains "x" if input.a', {"a": True}).denies == ("x",)
