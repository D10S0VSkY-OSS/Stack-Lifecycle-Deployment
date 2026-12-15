# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Terragrunt: flag mapping, run vs shortcut commands, backend and variables."""

from pathlib import Path

import pytest

from src.worker.domain.interfaces.engine import EngineOptionsError
from src.worker.providers.engines import terragrunt
from src.worker.providers.engines.terragrunt import TerragruntEngine, flag_argv
from test_unit.conftest import with_engine

pytestmark = pytest.mark.usefixtures("no_downloads")


def tg(params, **options):
    return with_engine(params, "terragrunt", **options)


def test_flags_render_switches_values_and_repeats():
    argv = flag_argv({"all": True, "fail-fast": False, "parallelism": 4, "filter": ["a", "b"]})
    assert argv == ["--all", "--parallelism", "4", "--filter", "a", "--filter", "b"]


def test_unknown_flag_is_rejected():
    with pytest.raises(EngineOptionsError, match="not a `terragrunt run` flag"):
        TerragruntEngine().validate_options({"flags": {"rm-rf": True}})


@pytest.mark.parametrize("managed", ["tf-path", "non-interactive", "no-color"])
def test_flags_sld_manages_cannot_be_overridden(managed):
    with pytest.raises(EngineOptionsError):
        TerragruntEngine().validate_options({"flags": {managed: "/evil"}})


def test_switch_needs_boolean():
    with pytest.raises(EngineOptionsError, match="switch"):
        TerragruntEngine().validate_options({"flags": {"all": "yes"}})


def test_unknown_option_is_rejected():
    with pytest.raises(EngineOptionsError):
        TerragruntEngine().validate_options({"flagz": {}})


def test_without_flags_runs_the_shortcut_commands(params, workspace):
    plan = TerragruntEngine().commands("plan", tg(params, tf_args=["-target=x"]), workspace)
    assert plan[0][:2] == ["/bin-cache/terragrunt", "init"]
    assert plan[1][:2] == ["/bin-cache/terragrunt", "plan"]
    assert "-out=vpc.tfplan" in plan[1] and plan[1][-1] == "-target=x"


def test_flags_switch_to_terragrunt_run(params, workspace):
    options = {"flags": {"log-level": "debug", "source-update": True}}
    plan = TerragruntEngine().commands("plan", tg(params, **options), workspace)[1]
    separator = plan.index("--")
    assert plan[:2] == ["/bin-cache/terragrunt", "run"]
    assert plan[2:separator] == ["--log-level", "debug", "--source-update"]
    assert plan[separator + 1] == "plan" and "-out=vpc.tfplan" in plan


def test_run_all_saves_plans_in_out_dir_and_drops_auto_approve(params, workspace):
    options = {"flags": {"all": True, "parallelism": 2}}
    apply = TerragruntEngine().commands("apply", tg(params, **options), workspace)[0]
    assert "--all" in apply and "--out-dir" in apply and "--parallelism" in apply
    assert "-auto-approve" not in apply and "vpc.tfplan" not in apply


@pytest.mark.parametrize("action", ["plan", "apply", "destroy", "drift", "import"])
def test_run_all_saved_plans_only_on_plan_and_apply_commands(params, workspace, action):
    """--out-dir makes terragrunt append the unit's plan file: init would reject it."""
    options = {"flags": {"all": True, "out-dir": "/plans"}}
    for argv in TerragruntEngine().commands(action, tg(params, **options), workspace):
        command = argv[argv.index("--") + 1]
        assert "--all" in argv
        assert ("--out-dir" in argv) == (command == action and action in ("plan", "apply"))


def test_tf_binary_and_version_reach_terragrunt_through_env(params, workspace, monkeypatch):
    installs = []

    def install(tool, version):
        installs.append((tool, version))
        return Path(f"/cache/{version}")

    monkeypatch.setattr(terragrunt.download, "install", install)
    options = {"tf_binary": "tofu", "tf_version": "1.8.0"}
    env = TerragruntEngine().extra_env(tg(params, **options), workspace)
    assert env["TG_TF_PATH"] == env["TERRAGRUNT_TFPATH"] == "/cache/1.8.0/tofu"
    assert env["PATH"].startswith("/cache/1.8.0") and env["TF_VAR_cidr"] == "10.0.0.0/16"
    assert ("tofu", "1.8.0") in installs


@pytest.mark.parametrize("version", ["v0.73.0", "0.50.1"])
def test_flags_need_a_terragrunt_with_run(params, version):
    old = tg(params, flags={"all": True}).model_copy(update={"version": version})
    with pytest.raises(EngineOptionsError, match="no `run` command"):
        TerragruntEngine().install(old)
    TerragruntEngine().install(old.model_copy(update={"engine_options": {}}))  # shortcuts ok


@pytest.mark.parametrize(
    ("config", "options", "expected"),
    [
        (None, {}, True),
        ('remote_state {\n  backend = "s3"\n}\n', {}, False),
        (None, {"flags": {"all": True}}, False),
        ('remote_state {\n  backend = "s3"\n}\n', {"sld_backend": True}, True),
    ],
)
def test_sld_backend_only_where_the_module_has_none(params, workspace, config, options, expected):
    if config:
        (workspace.path / "terragrunt.hcl").write_text(config)
    TerragruntEngine().write_state_config(tg(params, **options), workspace)
    assert (workspace.path / "custom_net-vpc-dev.tf").exists() is expected


def test_variables_fall_back_to_terragrunt_inputs(params, workspace):
    (workspace.path / "terragrunt.hcl").write_text('inputs = {\n  region = "eu-west-1"\n}\n')
    found = TerragruntEngine().discover_variables(tg(params), workspace)
    assert found == {"variable": {"region": {"default": "eu-west-1"}}}
