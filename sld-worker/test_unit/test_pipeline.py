# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Typed params from the task payload to the engine, and the action runner."""

from pathlib import Path

import pytest

from src.worker.application import pipeline as pipeline_module
from src.worker.application import run_action as runner
from src.worker.application.brownfield import write_import_blocks
from src.worker.application.pipeline import Pipeline
from src.worker.domain.entities.worker import DeployParams, DownloadGitRepoParams
from src.worker.providers.engines import ENGINES
from src.worker.tasks.helpers import run_dir


@pytest.fixture(autouse=True)
def private_work_root(tmp_path, monkeypatch, no_downloads):
    monkeypatch.setattr(run_dir, "_WORK_ROOT", str(tmp_path))


def recorder(codes: dict[str, int] | None = None):
    calls: list[list[str]] = []

    def command(argv, channel, cwd=None, env=None):
        calls.append(argv)
        return (codes or {}).get(argv[1], 0), [" ".join(argv)]

    return calls, command


def test_payload_engine_options_reach_the_engine_argv(params, monkeypatch):
    payload = params.model_dump() | {
        "iac_type": "terragrunt",
        "engine_options": {"flags": {"all": True}, "tf_args": ["-lock=false"]},
    }
    calls, command = recorder()
    monkeypatch.setattr(runner, "run_command", command)
    Pipeline(DeployParams(**payload)).execute_plan()
    assert calls[-1][:3] == ["terragrunt", "run", "--all"]
    assert calls[-1][-1] == "-lock=false"


def test_params_keys_and_default_vars_file(params):
    assert params.state_key == "custom_net-squad1-dev-vpc"
    assert params.lock_key == "lock:ws-a:custom_net-squad1-dev-vpc"
    assert params.vars_file == "vpc.tfvars.json"
    assert params.model_copy(update={"variables_file": "a.tfvars"}).vars_file == "a.tfvars"


def test_equal_names_in_two_workspaces_share_no_dir_lock_or_stack(params):
    from src.worker.domain.entities.worker import namespaced
    from src.worker.tasks.helpers import run_dir

    a = params.model_copy(update={"state_key": "ws-aa--1"})
    b = params.model_copy(update={"workspace_id": "ws-b", "state_key": "ws-bb--2"})
    assert run_dir._path(a.run_identity) != run_dir._path(b.run_identity)
    assert a.lock_key != b.lock_key
    assert namespaced(a) != namespaced(b)
    # Even a legacy key (built from names) differs once the workspace is in it.
    legacy_b = params.model_copy(update={"workspace_id": "ws-b"})
    assert run_dir._path(params.run_identity) != run_dir._path(legacy_b.run_identity)
    assert params.lock_key != legacy_b.lock_key


def test_a_payload_without_workspace_is_refused(params):
    import pytest

    with pytest.raises(ValueError, match="workspace_id"):
        DeployParams(**(params.model_dump() | {"workspace_id": ""}))


def test_the_state_key_from_the_api_wins_over_the_names(params):
    payload = params.model_dump() | {"state_key": "ws-abc--123"}
    assert DeployParams(**payload).state_key == "ws-abc--123"


def test_git_pull_params_default_to_terraform_without_options():
    spec = DownloadGitRepoParams(
        git_repo="r", name="n", stack_name="s", environment="e", squad="q", branch="b",
        project_path="", workspace_id="ws-a",
    )  # fmt: skip
    assert spec.iac_type == "terraform" and spec.engine_options == {}


def test_git_pull_validates_engine_options(params):
    spec = DownloadGitRepoParams(**params.model_dump() | {"iac_type": "pulumi"})
    with pytest.raises(Exception, match="backend_url"):
        Pipeline(spec).get_variables()


def test_failed_command_stops_the_run(params):
    calls, command = recorder({"init": 1})
    result = runner.run_action(ENGINES["terraform"], params, "plan", Path("/b"), command=command)
    assert result["rc"] == 1 and [argv[1] for argv in calls] == ["init"]


def test_unsupported_action_is_a_clean_failure(params):
    pulumi = params.model_copy(update={"iac_type": "pulumi"})
    result = runner.run_action(ENGINES["pulumi"], pulumi, "drift", Path("/b"))
    assert result["rc"] == 1 and "does not support drift" in result["stdout"][0]


def test_drift_exit_code_two_means_drift(params):
    calls, command = recorder({"plan": 2})
    result = runner.run_action(ENGINES["tofu"], params, "drift", Path("/b"), command=command)
    assert result["rc"] == 2 and result["drift"] is True


@pytest.mark.parametrize("fails", [False, True])
def test_outputs_published_after_apply_never_after_plan(params, monkeypatch, fails):
    sent = []

    def publish(*args):
        if fails:
            raise ConnectionError("remote state down")
        sent.append(args)

    monkeypatch.setattr(runner.remote_state, "publish_outputs", publish)
    monkeypatch.setattr(ENGINES["cdk"], "outputs", lambda *a: {"url": "x"}, raising=False)
    cdk = params.model_copy(update={"iac_type": "cdk", "version": "2.1.0"})
    _, command = recorder()
    runner.run_action(ENGINES["cdk"], cdk, "plan", Path("/b"), command=command)
    assert sent == []
    result = runner.run_action(ENGINES["cdk"], cdk, "apply", Path("/b"), command=command)
    assert result["rc"] == 0
    if fails:
        assert any("outputs not published" in line for line in result["stdout"])
    else:
        assert sent == [(cdk.state_key, "cdk", {"url": "x"}, cdk.state_token)]


@pytest.mark.parametrize(
    "block",
    [{"address": "aws_s3_bucket.b", "id": "x${file(\"/etc/passwd\")}"},
     {"address": "aws_s3_bucket.b\n}", "id": "x"}, {"address": "", "id": "x"}],
)  # fmt: skip
def test_import_blocks_reject_hcl_injection(params, workspace, block):
    with pytest.raises(ValueError, match="invalid import block"):
        write_import_blocks(params.model_copy(update={"import_blocks": [block]}), workspace)


def test_import_blocks_only_while_the_state_is_empty(params, monkeypatch):
    with_blocks = params.model_copy(
        update={"import_blocks": [{"address": "aws_s3_bucket.b", "id": "b"}]}
    )
    monkeypatch.setattr(pipeline_module.brownfield, "state_has_resources", lambda _: True)
    assert "skipped" in Pipeline(with_blocks).set_import_blocks_unless_managed()["stdout"]
    monkeypatch.setattr(pipeline_module.brownfield, "state_has_resources", lambda _: False)
    assert "1 import block" in Pipeline(with_blocks).set_import_blocks_unless_managed()["stdout"]
