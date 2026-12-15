# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Golden argv of the terraform family, pinned before the engine refactor.

Existing terraform/tofu/terragrunt deploys must keep running exactly these
commands with exactly these result keys.
"""

from pathlib import Path

import pytest

from src.worker.application.run_action import run_action
from src.worker.domain.entities.worker import DeployParams
from src.worker.providers.engines import engine_for
from src.worker.tasks.helpers import run_dir

PLAN_TF = ["plan", "-input=false", "-refresh", "-no-color", "-var-file=vpc.tfvars.json",
           "-out=vpc.tfplan"]  # fmt: skip
INIT = ["init", "-no-color", "-input=false", "--upgrade"]
TF_GOLDEN = {
    "plan": [INIT, PLAN_TF],
    "apply": [["apply", "-input=false", "-auto-approve", "-no-color", "vpc.tfplan"]],
    "destroy": [
        INIT,
        ["destroy", "-input=false", "-auto-approve", "-no-color", "-var-file=vpc.tfvars.json"],
    ],  # fmt: skip
    "drift": [
        INIT,
        [
            "plan",
            "-input=false",
            "-refresh",
            "-no-color",
            "-detailed-exitcode",
            "-var-file=vpc.tfvars.json",
        ],
    ],  # fmt: skip
    "import": [
        INIT,
        [
            "plan",
            "-input=false",
            "-no-color",
            "-var-file=vpc.tfvars.json",
            "-generate-config-out=generated.tf",
        ],
    ],  # fmt: skip
}
TG_GOLDEN = {
    "plan": [INIT, ["plan", "-input=false", "-refresh", "-no-color", "-out=vpc.tfplan"]],
    "apply": TF_GOLDEN["apply"],
    "destroy": [INIT, ["destroy", "-input=false", "-auto-approve", "-no-color"]],
    "drift": [INIT, ["plan", "-input=false", "-refresh", "-no-color", "-detailed-exitcode"]],
    "import": [INIT, ["plan", "-input=false", "-no-color", "-generate-config-out=generated.tf"]],
}
RESULT_KEYS = {"command", "deploy", "squad", "stack_name", "environment", "rc", "tfvars_files",
               "remote_state", "project_path", "stdout"}  # fmt: skip


def make_params(iac_type: str) -> DeployParams:
    return DeployParams(
        git_repo="https://example.com/repo.git",
        name="vpc",
        stack_name="custom_net",
        environment="dev",
        squad="squad1",
        branch="main",
        iac_type=iac_type,
        version="1.9.0",
        variables={"cidr": "10.0.0.0/16"},
        secreto={"custom_provider_keyfile_json": "{}"},
        task_id="t-1",
        workspace_id="ws-a",
    )


def run(params: DeployParams, action: str) -> tuple[list[list[str]], dict]:
    """Run one action with a recording command; return (argv list, result)."""
    calls: list[list[str]] = []

    def record(argv, channel, cwd=None, env=None):
        calls.append(argv)
        return 0, [f"ran {argv[1]}"]

    engine = engine_for(params.iac_type)
    result = run_action(engine, params, action, Path("/tmp/1.9.0"), command=record)
    return calls, result


@pytest.fixture(autouse=True)
def private_work_root(tmp_path, monkeypatch):
    monkeypatch.setattr(run_dir, "_WORK_ROOT", str(tmp_path))
    # terragrunt resolves its terraform binary for TG_TF_PATH; never download here
    monkeypatch.setattr(
        "src.worker.providers.hashicorp.download.install",
        lambda tool, version: Path(f"/tmp/{version}"),
    )


@pytest.mark.parametrize(
    ("iac_type", "golden"),
    [("terraform", TF_GOLDEN), ("tofu", TF_GOLDEN), ("terragrunt", TG_GOLDEN)],
)
@pytest.mark.parametrize("action", ["plan", "apply", "destroy", "drift", "import"])
def test_argv_and_result_shape_are_unchanged(iac_type, golden, action):
    calls, result = run(make_params(iac_type), action)
    assert [argv[0] for argv in calls] == [f"/tmp/1.9.0/{iac_type}"] * len(calls)
    assert [argv[1:] for argv in calls] == golden[action]
    assert RESULT_KEYS <= set(result) and result["rc"] == 0
    assert result["command"] == action and result["deploy"] == "vpc"
    assert ("drift" in result) == (action == "drift")
