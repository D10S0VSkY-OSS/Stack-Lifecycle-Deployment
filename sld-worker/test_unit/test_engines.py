# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Dispatch table and the argv every engine builds."""

import subprocess
import sys

import pytest

from src.worker.domain.interfaces.engine import EngineOptionsError
from src.worker.providers.engines import ENGINES, engine_for
from src.worker.providers.engines.ansible import AnsibleEngine
from src.worker.providers.engines.cdk import CdkEngine
from src.worker.providers.engines.cloudformation import CloudFormationEngine
from src.worker.providers.engines.hashicorp import HashicorpEngine
from src.worker.providers.engines.helm import HelmEngine
from src.worker.providers.engines.kustomize import KustomizeEngine
from src.worker.providers.engines.outputs_file import read_outputs
from src.worker.providers.engines.pulumi import PulumiEngine
from src.worker.providers.engines.terragrunt import TerragruntEngine
from src.worker.providers.hashicorp.download import checked_version
from test_unit.conftest import with_engine

OPTIONS = {"pulumi": {"backend_url": "s3://state"}}


@pytest.mark.parametrize(
    ("iac_type", "engine_class"),
    [
        ("terraform", HashicorpEngine),
        ("tofu", HashicorpEngine),
        ("terragrunt", TerragruntEngine),
        ("cloudformation", CloudFormationEngine),
        ("pulumi", PulumiEngine),
        ("cdk", CdkEngine),
        ("ansible", AnsibleEngine),
        ("helm", HelmEngine),
        ("kustomize", KustomizeEngine),
        ("Terraform", HashicorpEngine),
        (None, HashicorpEngine),
    ],
)
def test_each_iac_type_dispatches_to_its_engine(iac_type, engine_class):
    engine = engine_for(iac_type)
    assert isinstance(engine, engine_class)
    assert engine.name == (iac_type or "terraform").lower()


def test_unknown_iac_type_is_rejected():
    with pytest.raises(EngineOptionsError, match="chef"):
        engine_for("chef")


@pytest.mark.parametrize("name", sorted(ENGINES))
def test_every_engine_builds_argv_lists_for_its_actions(
    name, params, workspace, monkeypatch, no_downloads
):
    monkeypatch.setattr("shutil.which", lambda _: "/usr/bin/npx")
    engine = ENGINES[name]
    tuned = with_engine(params, name, **OPTIONS.get(name, {}))
    for action in engine.actions:
        commands = engine.commands(action, tuned, workspace)
        assert commands and all(isinstance(a, str) for argv in commands for a in argv)


@pytest.mark.parametrize(
    ("name", "first_word"),
    [("pulumi", "/bin-cache/pulumi"), ("cdk", "npx"), ("cloudformation", sys.executable)],
)
def test_non_terraform_engines_run_their_own_tool(name, first_word, params, workspace):
    tuned = with_engine(params, name, **OPTIONS.get(name, {}))
    assert ENGINES[name].commands("destroy", tuned, workspace)[-1][0] == first_word


def test_terraform_family_supports_drift_and_import_the_rest_do_not():
    family = {"terraform", "tofu", "terragrunt"}
    for name, engine in ENGINES.items():
        assert ({"drift", "import"} <= engine.actions) == (name in family)


def test_terraform_rejects_engine_options():
    with pytest.raises(EngineOptionsError):
        ENGINES["terraform"].validate_options({"flags": {}})


@pytest.mark.parametrize("version", ["../../etc", "1.2", "1.2.3;rm", "latest", ""])
def test_tool_versions_must_be_semver(version):
    with pytest.raises(ValueError):
        checked_version(version)
    assert checked_version("v1.2.4") == "1.2.4"


def test_cloudformation_cli_runs_from_a_checkout_that_shadows_the_worker(params, workspace):
    (workspace.path / "src").mkdir()
    (workspace.path / "src" / "__init__.py").write_text("raise SystemExit('shadowed')")
    (workspace.path / "config.py").write_text("raise SystemExit('shadowed')")
    env = ENGINES["cloudformation"].extra_env(params, workspace)
    cli = ENGINES["cloudformation"].commands("plan", params, workspace)[0][:4]
    done = subprocess.run(
        [*cli, "-h"], cwd=workspace.path, env={"HOME": "/tmp", **env}, capture_output=True,
        text=True,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr


def test_cloudformation_template_must_stay_in_the_checkout():
    with pytest.raises(EngineOptionsError, match="inside the stack"):
        ENGINES["cloudformation"].validate_options({"template_file": "../../etc/passwd"})


def test_pulumi_needs_a_persistent_backend():
    with pytest.raises(EngineOptionsError, match="backend_url"):
        ENGINES["pulumi"].validate_options({})
    with pytest.raises(EngineOptionsError, match="persistent"):
        ENGINES["pulumi"].validate_options({"backend_url": "file:///tmp/x"})


def test_cdk_outputs_are_flattened_per_stack(params, workspace):
    workspace.outputs_file.parent.mkdir()
    workspace.outputs_file.write_text('{"Web": {"Url": "https://x"}}')
    assert CdkEngine().outputs(params, workspace, {}) == {"Web.Url": "https://x"}
    workspace.outputs_file.unlink()
    assert CdkEngine().outputs(params, workspace, {}) == {}  # after destroy: clears them


def test_outputs_file_symlink_is_refused(tmp_path):
    secret = tmp_path / "secret.json"
    secret.write_text('{"vault": "key"}')
    (tmp_path / "o.json").symlink_to(secret)
    with pytest.raises(OSError):
        read_outputs(tmp_path / "o.json")
