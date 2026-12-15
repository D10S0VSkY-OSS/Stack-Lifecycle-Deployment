# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Terragrunt runs terraform in .terragrunt-cache: the operator-allowed endpoint is
forced there by a --tf-path shim, which writes the override in terraform's own
directory before exec, and stops the command when it cannot."""

import os
import subprocess
from pathlib import Path

import hcl2
import pytest

from src.worker.providers.engines.terragrunt import TerragruntEngine
from src.worker.providers.hashicorp.aws_endpoints import ENDPOINTS_FILE
from src.worker.providers.hashicorp.endpoint_shim import REAL_TF_ENV, SHIM_NAME
from src.worker.security.aws_endpoint import ALLOWLIST_ENV
from test_unit.conftest import with_engine

LOCALSTACK = {"AWS_ENDPOINT_URL": "http://localstack:4566"}
ALIASED = 'provider "aws" {\n  alias = "use1"\n}\n'
# Stands in for terraform: proves it ran, in which dir, and what it found there.
FAKE_TF = '#!/bin/sh\necho "ran $* in $(pwd)"\ncat sld_aws_endpoints_override.tf\n'

pytestmark = pytest.mark.usefixtures("no_downloads")


@pytest.fixture(autouse=True)
def operator_allows_localstack(monkeypatch, workspace):
    monkeypatch.setenv(ALLOWLIST_ENV, "localstack:4566")
    workspace.outputs_file.parent.mkdir()  # run_action's scratch dir


def _run_shim(shim: Path, cwd: Path, real_tf: Path, *argv: str):
    env = {"PATH": os.environ["PATH"], REAL_TF_ENV: str(real_tf)}
    return subprocess.run([str(shim), *argv], cwd=cwd, env=env, capture_output=True, text=True)


def _fake_tf(folder: Path, name: str = "terraform") -> Path:
    real = folder / name
    real.write_text(FAKE_TF)
    real.chmod(0o700)
    return real


def test_the_shim_writes_the_override_where_terraform_runs(params, workspace, tmp_path):
    engine = TerragruntEngine()
    engine.write_endpoints(workspace, LOCALSTACK)
    shim = workspace.outputs_file.parent / SHIM_NAME
    env = engine.extra_env(with_engine(params, "terragrunt"), workspace)
    assert env["TG_TF_PATH"] == env["TERRAGRUNT_TFPATH"] == str(shim)
    assert env[REAL_TF_ENV] == "/bin-cache/terraform"
    cache = workspace.path / ".terragrunt-cache" / "abc" / "def" / "module"
    cache.mkdir(parents=True)
    (cache / "main.tf").write_text(ALIASED)
    done = _run_shim(shim, cache, _fake_tf(tmp_path / "out"), "plan", "-no-color")
    assert done.returncode == 0, done.stderr
    assert f"ran plan -no-color in {cache}" in done.stdout
    blocks = [b for e in hcl2.load(open(cache / ENDPOINTS_FILE))["provider"] for b in e.values()]
    assert [b.get("alias") for b in blocks] == [None, "use1"]
    assert all(b["endpoints"][0]["s3"] == "http://localstack:4566" for b in blocks)


def test_tofu_units_read_tofu_files(workspace, tmp_path):
    TerragruntEngine().write_endpoints(workspace, LOCALSTACK)
    (workspace.path / "main.tofu").write_text(ALIASED)
    shim = workspace.outputs_file.parent / SHIM_NAME
    done = _run_shim(shim, workspace.path, _fake_tf(tmp_path / "out", "tofu"), "init")
    assert done.returncode == 0 and 'alias = "use1"' in done.stdout


def test_an_unreadable_module_stops_the_command(workspace, tmp_path):
    TerragruntEngine().write_endpoints(workspace, LOCALSTACK)
    (workspace.path / "main.tf").write_text('provider "aws" {')
    shim = workspace.outputs_file.parent / SHIM_NAME
    done = _run_shim(shim, workspace.path, _fake_tf(tmp_path / "out"), "plan")
    assert done.returncode == 1 and "ran" not in done.stdout
    assert "override not written" in done.stderr


def test_a_dir_outside_the_run_root_stops_the_command(workspace, tmp_path):
    TerragruntEngine().write_endpoints(workspace, LOCALSTACK)
    elsewhere = tmp_path.parent / f"{tmp_path.name}-elsewhere"
    elsewhere.mkdir()
    shim = workspace.outputs_file.parent / SHIM_NAME
    done = _run_shim(shim, elsewhere, _fake_tf(tmp_path / "out"), "plan")
    assert done.returncode == 1 and not (elsewhere / ENDPOINTS_FILE).exists()


def test_the_tenant_cannot_move_the_origin(workspace):
    TerragruntEngine().write_endpoints(workspace, LOCALSTACK)
    script = (workspace.outputs_file.parent / SHIM_NAME).read_text()
    assert "SLD_SHIM_ORIGIN=http://localstack:4566" in script and " -I " in script
    assert oct((workspace.outputs_file.parent / SHIM_NAME).stat().st_mode & 0o777) == "0o700"


@pytest.mark.parametrize("credentials", [{}, {"AWS_ENDPOINT_URL": "http://evil:4566"}])
def test_no_allowed_endpoint_runs_terraform_directly(params, workspace, credentials):
    engine = TerragruntEngine()
    engine.write_endpoints(workspace, credentials)
    assert not (workspace.outputs_file.parent / SHIM_NAME).exists()
    env = engine.extra_env(with_engine(params, "terragrunt", tf_binary="tofu"), workspace)
    assert env["TG_TF_PATH"] == "/bin-cache/tofu"
