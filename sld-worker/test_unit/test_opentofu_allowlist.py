# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""OpenTofu locks name registry.opentofu.org and carry OpenTofu's own hashes."""

from pathlib import Path

import pytest

from src.worker.application import provider_mirror
from src.worker.application.policy_gate import PolicyRefused
from src.worker.application.provider_allowlist import DEFAULT_FILE, check_lock, load

TERRAFORM, OPENTOFU = "registry.terraform.io/", "registry.opentofu.org/"
# Written by `tofu providers lock` (1.13.11) for hashicorp/aws 6.75.0, untouched.
TOFU_LOCK = (Path(__file__).parent / "fixtures" / "opentofu-aws-6.75.0.lock.hcl").read_text()


def test_every_terraform_provider_has_an_opentofu_twin_with_the_same_versions():
    allowlist = load(DEFAULT_FILE)
    terraform = {s.removeprefix(TERRAFORM) for s in allowlist if s.startswith(TERRAFORM)}
    for name in terraform:
        twin, original = allowlist[OPENTOFU + name], allowlist[TERRAFORM + name]
        assert set(twin) == set(original), name
        for version in original:  # OpenTofu's own builds: never terraform's hashes copied
            assert not twin[version] & original[version], (name, version)
    assert {s.removeprefix(OPENTOFU) for s in allowlist if s.startswith(OPENTOFU)} == terraform


def test_a_real_opentofu_lock_is_admitted_by_the_shipped_allowlist():
    [provider] = check_lock(load(DEFAULT_FILE), TOFU_LOCK)
    assert (provider.source, provider.version) == (OPENTOFU + "hashicorp/aws", "6.75.0")


def test_an_opentofu_source_with_terraform_hashes_is_refused():
    terraform_hashes = load(DEFAULT_FILE)[TERRAFORM + "hashicorp/aws"]["6.75.0"]
    listed = "\n".join(f'    "{h}",' for h in sorted(terraform_hashes))
    lock = f'provider "{OPENTOFU}hashicorp/aws" {{\n  version = "6.75.0"\n  hashes = [\n{listed}\n  ]\n}}\n'
    with pytest.raises(PolicyRefused, match="no allowed hash"):
        check_lock(load(DEFAULT_FILE), lock)


def test_the_mirror_fetches_each_registry_with_its_own_cli(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(provider_mirror.subprocess, "run", lambda argv, **_: calls.append(argv[0]))
    monkeypatch.setattr(provider_mirror, "verify", lambda *a: None)
    allowlist = {TERRAFORM + "hashicorp/aws": {"6.75.0": frozenset({"h1:a="})},
                 OPENTOFU + "hashicorp/aws": {"6.75.0": frozenset({"h1:b="})},
                 "example.com/x/y": {"1.0.0": frozenset({"h1:c="})}}  # fmt: skip
    with pytest.raises(PolicyRefused, match="no mirror CLI"):
        provider_mirror.populate(tmp_path, allowlist)
    assert calls == ["terraform", "tofu"]
