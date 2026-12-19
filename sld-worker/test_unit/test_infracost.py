# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Plan costs from the Infracost CLI: real answers as fixtures, the built-in as fallback."""

import json
import subprocess
from pathlib import Path

import pytest

from src.worker import infracost
from src.worker.application import run_action

FIXTURES = Path(__file__).parent / "fixtures"
CONFIG = {"kind": "price-api", "url": "http://coin-api:8095", "api_key": "sealed"}
PLANS = [{"format": "terraform-plan", "project": "vpc", "plan": {"secret": "in-the-plan"}}]
BUILTIN = {"monthly": 3.0}


def answers(monkeypatch, outcome):
    seen = {}

    def run(argv, **kwargs):
        config = json.loads((kwargs["cwd"] / argv[argv.index("--config-file") + 1]).read_text())
        seen.update(argv=argv, env=kwargs["env"], timeout=kwargs["timeout"], config=config)
        if isinstance(outcome, Exception):
            raise outcome
        return subprocess.CompletedProcess(argv, 0, (FIXTURES / outcome).read_text(), "")

    monkeypatch.setattr(infracost.subprocess, "run", run)
    return seen


def estimate(plans=PLANS, config=CONFIG):
    return infracost.estimate(config, plans, BUILTIN, lambda key: f"plain-{key}")


def test_an_answer_becomes_the_deployment_cost(monkeypatch):
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "cloud-secret")
    seen = answers(monkeypatch, "infracost_ok.json")
    cost = estimate()
    assert cost["monthly"] == 251.11 and cost["currency"] == "USD"
    assert cost["breakdown"][0] == {"type": "aws_instance", "monthly": 140.66}
    assert cost["estimator"] == "price-api" and cost["unpriced_count"] == 0
    assert seen["env"]["INFRACOST_API_KEY"] == "plain-sealed"
    assert "AWS_SECRET_ACCESS_KEY" not in seen["env"] and "plain-sealed" not in str(seen["argv"])
    project = seen["config"]["projects"][0]
    assert project["name"] == "vpc" and not Path(project["path"]).exists()  # cleaned up


def test_a_failed_price_api_is_never_a_cost_of_zero(monkeypatch):
    answers(monkeypatch, "infracost_api_error.json")  # exit 0 and a total of "0"
    cost = estimate()
    assert cost["monthly"] == 3.0 and cost["estimator"] == "builtin" and cost["fallback_reason"]


def test_a_price_the_api_does_not_know_is_counted_not_hidden(monkeypatch):
    answers(monkeypatch, "infracost_missing_price.json")  # an instance and a database at "0"
    cost = estimate()
    assert cost["estimator"] == "price-api" and cost["unpriced_count"] == 2


@pytest.mark.parametrize(
    "failure",
    [FileNotFoundError("infracost"), subprocess.TimeoutExpired("infracost plain-sealed", 30),
     subprocess.CalledProcessError(1, "infracost", stderr="plain-sealed")],
)  # fmt: skip
def test_any_failure_keeps_the_builtin_and_hides_the_key(monkeypatch, failure):
    answers(monkeypatch, failure)
    cost = estimate()
    assert cost["monthly"] == 3.0 and "plain-sealed" not in json.dumps(cost)


@pytest.mark.parametrize(
    ("url", "ok"),
    [("https://prices.example", True), ("http://localhost:8095", True),
     ("http://coin-api:8095", True), ("http://prices.example", False), ("http://10.0.0.5", False),
     ("http://[2001:db8::5]:8095", False), ("http://167772165", False),
     ("file:///etc/passwd", False), ("https://user:pw@prices.example", False), ("", False)],
)  # fmt: skip
def test_the_key_travels_over_https_or_inside_the_network(monkeypatch, url, ok):
    seen = answers(monkeypatch, "infracost_ok.json")
    cost = estimate(config=CONFIG | {"url": url})
    assert bool(seen) is ok and (cost["estimator"] == "price-api") is ok


def test_a_template_is_not_sent_to_a_tool_that_cannot_price_it(monkeypatch):
    seen = answers(monkeypatch, "infracost_ok.json")
    cost = estimate([{"format": "cloudformation-template", "project": "a", "template": {}}])
    assert not seen and cost["fallback_reason"]


def test_the_platform_setting_picks_the_estimator(params, workspace, monkeypatch):
    class Engine:
        def estimate_cost(self, *_):
            return BUILTIN

        def estimate_inputs(self, *_):
            return PLANS

    answers(monkeypatch, "infracost_ok.json")
    monkeypatch.setattr(run_action, "decrypt", lambda key: key)
    chosen = params.model_copy(update={"cost_estimator": CONFIG})
    assert run_action._estimate(Engine(), chosen, workspace)["estimator"] == "price-api"
