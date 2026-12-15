# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The plan read-back runs nothing the tenant's repository controls."""

from types import SimpleNamespace

import pytest

from src.worker.application import jobs, trusted_show
from src.worker.application.policy_gate import PolicyRefused
from src.worker.application.saved_plan import SavedPlan, digest, json_digest
from src.worker.runners.gated_deploy import without_credentials

LOCK = """
provider "registry.terraform.io/hashicorp/random" {
  version     = "3.6.3"
  constraints = "3.6.3"
  hashes = [
    "h1:Fnaec9vA8sZ8BXVlN3Xn9Jz3zghSETIKg7ch8oXhxno=",
  ]
}
"""


def test_providers_come_from_the_lock_and_only_from_public_registries():
    assert trusted_show.providers_of(LOCK) == [("registry.terraform.io/hashicorp/random", "3.6.3")]
    config = trusted_show.required_providers(trusted_show.providers_of(LOCK))
    assert 'source = "registry.terraform.io/hashicorp/random", version = "3.6.3"' in config
    for forged in (
        LOCK.replace("registry.terraform.io", "evil.example.com"),
        LOCK.replace('"h1:Fnaec9vA8sZ8BXVlN3Xn9Jz3zghSETIKg7ch8oXhxno=",', ""),
        LOCK.replace('version     = "3.6.3"', 'version = "3.6.3\\" } x = {"'),
    ):
        with pytest.raises(PolicyRefused, match="not trusted"):
            trusted_show.providers_of(forged)


def test_our_cli_config_installs_from_the_mirror_or_the_registries_only(tmp_path, monkeypatch):
    monkeypatch.setenv(trusted_show.MIRROR_ENV, "/opt/mirror")
    trusted_show.prepare(tmp_path, LOCK, tmp_path / "cli.tfrc")
    assert "filesystem_mirror" in (tmp_path / "cli.tfrc").read_text()
    engine = trusted_show.ReadBackEngine(SimpleNamespace(name="terraform"), tmp_path / "cli.tfrc")
    workspace = SimpleNamespace(binaries=tmp_path)
    [argv] = engine.commands("init_trusted", None, workspace)
    assert "-lockfile=readonly" in argv and "-backend=false" in argv
    assert engine.extra_env(None, workspace)["TF_CLI_CONFIG_FILE"] == str(tmp_path / "cli.tfrc")


def test_the_read_back_step_never_checks_the_repository_out():
    ran = []
    pipeline = SimpleNamespace(
        download_git_repo=lambda: ran.append("clone"),
        download_binary=lambda: ran.append("binary"),
        show_saved_plan=lambda: ran.append("show") or {"plan": None},
    )
    jobs.show_stage(pipeline, lambda *a: None)
    assert ran == ["binary", "show"]


def test_the_read_back_params_carry_no_repo_path_and_no_git_token():
    params = SimpleNamespace(model_copy=lambda update: update)
    hidden = without_credentials(params)
    assert hidden["project_path"] == "" and hidden["git_token"] == ""


def test_the_dispatcher_refuses_an_apply_that_reports_another_plan():
    judged = SavedPlan(b"plan", digest(b"plan"), json_digest({"a": 1}))
    honest = {"applied_plan": {"sha256": digest(b"plan"), "plan_digest": json_digest({"a": 1})}}
    judged.confirm_applied(honest)
    for lying in ({}, {"applied_plan": {"sha256": "x", "plan_digest": json_digest({"a": 1})}}):
        with pytest.raises(PolicyRefused, match="PLAN_TAMPERED"):
            judged.confirm_applied(lying)
