# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Coin plan estimates: what each engine sends, and the built-in one as fallback."""

import json
import urllib.error

import pytest

from src.worker import coin
from src.worker.application import run_action
from src.worker.providers.engines.cdk import CdkEngine
from src.worker.providers.engines.cloudformation import CloudFormationEngine
from src.worker.providers.engines.pulumi import PulumiEngine
from src.worker.providers.engines.terragrunt import TerragruntEngine, plans_json_dir
from src.worker.security.workspace_files import UnsafeWorkspaceWrite
from test_unit.conftest import with_engine

CONFIG = {"url": "https://coin.example", "workspace_id": "w-1", "api_key": "sealed"}
ANSWER = {
    "currency": "USD", "before_month": 0, "after_month": 12.5, "delta_month": 12.5,
    "unpriced_count": 2, "approximate_count": 1,
    "projects": [{"resources": [{"type": "aws_instance", "after_month": 12.5},
                                {"type": "aws_s3_bucket", "after_month": None}]}],
}  # fmt: skip


@pytest.mark.parametrize(
    ("url", "ok"),
    [("https://coin.example", True), ("http://localhost:8000", True),
     ("http://coin.example", False), ("file:///etc/passwd", False),
     ("https://user:pw@coin.example", False)],
)  # fmt: skip
def test_only_https_or_a_local_coin_gets_the_key(url, ok):
    if ok:
        assert coin.endpoint(url, "w-1").endswith("/api/v1/workspaces/w-1/iac/estimates")
    else:
        with pytest.raises(ValueError):
            coin.endpoint(url, "w-1")
    with pytest.raises(ValueError):
        coin.endpoint("https://coin.example", "../admin")


class FakeResponse:
    def __init__(self, body):
        self.body = json.dumps(body).encode()

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_a_coin_answer_becomes_the_deployment_cost(monkeypatch):
    sent = []

    def open_(request, timeout):
        sent.append(
            (request.full_url, request.get_header("Authorization"), json.loads(request.data))
        )
        return FakeResponse(ANSWER)

    monkeypatch.setattr(coin._OPENER, "open", open_)
    plans = [{"format": "terraform-plan", "project": "vpc", "plan": {}}]
    cost = coin.estimate(CONFIG, plans, "vpc", {"monthly": 1.0}, lambda key: f"plain-{key}")
    url, auth, body = sent[0]
    assert url == "https://coin.example/api/v1/workspaces/w-1/iac/estimates"
    assert auth == "Bearer plain-sealed" and body == {"label": "vpc", "plans": plans}
    assert cost["monthly"] == 12.5 and cost["unpriced_count"] == 2 and cost["estimator"] == "coin"
    assert cost["breakdown"] == [{"type": "aws_instance", "monthly": 12.5}]


@pytest.mark.parametrize(
    "failure",
    [urllib.error.HTTPError("u", 401, "no", {}, None), TimeoutError(), ValueError("bad json")],
)
def test_any_coin_failure_keeps_the_builtin_estimate_and_says_why(monkeypatch, failure):
    def open_(request, timeout):
        raise failure

    monkeypatch.setattr(coin._OPENER, "open", open_)
    plans = [{"format": "terraform-plan", "project": "vpc", "plan": {}}]
    cost = coin.estimate(CONFIG, plans, "vpc", {"monthly": 3.0}, lambda key: "secret-key")
    assert cost["monthly"] == 3.0 and cost["estimator"] == "builtin"
    assert cost["fallback_reason"] and "secret-key" not in json.dumps(cost)


def test_without_a_readable_plan_nothing_is_sent():
    cost = coin.estimate(CONFIG, [], "jobs", None, lambda key: key)
    assert "monthly" not in cost and cost["fallback_reason"]


def test_the_flag_off_keeps_the_builtin_estimate(params, workspace):
    class Engine:
        def estimate_cost(self, *_):
            return {"monthly": 7.0}

        def estimate_inputs(self, *_):
            raise AssertionError("Coin is off: nothing to read")

    assert run_action._estimate(Engine(), params, workspace) == {"monthly": 7.0}


def test_cloudformation_sends_its_template(params, workspace):
    (workspace.path / "template.yaml").write_text("Resources:\n  Q:\n    Type: AWS::SQS::Queue\n")
    plans = CloudFormationEngine().estimate_inputs(with_engine(params, "cloudformation"), workspace)
    assert plans == [{"format": "cloudformation-template", "project": "vpc",
                      "template": {"Resources": {"Q": {"Type": "AWS::SQS::Queue"}}}}]  # fmt: skip


def test_cdk_sends_one_template_per_stack_and_skips_nested(params, workspace):
    out = workspace.path / "cdk.out"
    out.mkdir()
    (out / "App.template.json").write_text('{"Resources": {}}')
    (out / "AppNested.nested.template.json").write_text("{}")
    plans = CdkEngine().estimate_inputs(with_engine(params, "cdk"), workspace)
    assert [p["project"] for p in plans] == ["App"]


def test_pulumi_has_nothing_coin_can_read(params, workspace):
    assert PulumiEngine().estimate_inputs(with_engine(params, "pulumi"), workspace) == []


def test_terragrunt_run_all_sends_one_plan_per_unit(params, workspace):
    for unit in ("net", "app/db"):
        folder = plans_json_dir(workspace) / unit
        folder.mkdir(parents=True)
        (folder / "tfplan.json").write_text('{"format_version": "1.2"}')
    tg = with_engine(params, "terragrunt", flags={"all": True})
    plans = TerragruntEngine().estimate_inputs(tg, workspace)
    assert [p["project"] for p in plans] == ["app/db", "net"]
    assert all(p["format"] == "terraform-plan" for p in plans)
    plan = TerragruntEngine().commands("plan", tg, workspace)[1]
    assert "--json-out-dir" in plan


def test_builtin_counts_pay_per_use_resources_instead_of_pricing_them_zero():
    from src.worker.cost import estimate_from_plan_json

    plan = {"planned_values": {"root_module": {
        "resources": [{"type": "aws_sqs_queue"}, {"type": "aws_iam_role"}],
        "child_modules": [{"resources": [{"type": "aws_s3_bucket"}]}],
    }}}  # fmt: skip
    cost = estimate_from_plan_json(plan)
    assert cost["monthly"] == 0 and cost["usage_priced"] == 2


def test_a_symlinked_unit_plan_is_never_read(params, workspace, tmp_path_factory):
    secret = tmp_path_factory.mktemp("host") / "secret.json"
    secret.write_text('{"token": "x"}')
    unit = plans_json_dir(workspace) / "net"
    unit.mkdir(parents=True)
    (unit / "tfplan.json").symlink_to(secret)
    tg = with_engine(params, "terragrunt", flags={"all": True})
    with pytest.raises(UnsafeWorkspaceWrite):
        TerragruntEngine().estimate_inputs(tg, workspace)


def test_a_symlinked_cdk_out_or_template_is_never_read(params, workspace, tmp_path_factory):
    host = tmp_path_factory.mktemp("host")
    (host / "Leak.template.json").write_text("{}")
    (workspace.path / "cdk.out").symlink_to(host)
    assert CdkEngine().estimate_inputs(with_engine(params, "cdk"), workspace) == []
    (workspace.path / "cdk.out").unlink()
    (workspace.path / "cdk.out").mkdir()
    (workspace.path / "cdk.out" / "App.template.json").symlink_to(host / "Leak.template.json")
    with pytest.raises(UnsafeWorkspaceWrite):
        CdkEngine().estimate_inputs(with_engine(params, "cdk"), workspace)


def test_reads_are_capped(tmp_path):
    from src.worker.security import workspace_files

    paths = []
    for n in range(workspace_files.MAX_READ_FILES + 1):
        paths.append(tmp_path / f"{n}.json")
        paths[-1].write_text("{}")
    with pytest.raises(UnsafeWorkspaceWrite):
        workspace_files.read_inside(tmp_path, paths)
