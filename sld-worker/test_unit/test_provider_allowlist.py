# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The dispatcher admits a gated read-back's providers only from its own allowlist."""

import base64
import hashlib
import json

import pytest

from src.worker.application import jobs, provider_allowlist
from src.worker.application.policy_gate import PolicyRefused
from src.worker.application.provider_allowlist import DEFAULT_FILE, check_lock, load, parse
from src.worker.application.provider_mirror import verify
from src.worker.runners import gated_deploy
from test_unit.test_gated_deploy import _params, _Stages

AWS = "registry.terraform.io/hashicorp/aws"
ZIP = b"PK\x03\x04 the aws provider"
GOOD = "zh:" + hashlib.sha256(ZIP).hexdigest()
ALLOWLIST = {AWS: {"6.75.0": frozenset({GOOD, "h1:abc="})}}


def _lock(source=AWS, version="6.75.0", hashes=(GOOD,)):
    listed = "\n".join(f'    "{h}",' for h in hashes)
    return f'provider "{source}" {{\n  version     = "{version}"\n  hashes = [\n{listed}\n  ]\n}}\n'


def test_an_allowed_provider_at_an_allowed_version_and_hash_is_admitted():
    [provider] = check_lock(ALLOWLIST, _lock(hashes=("h1:other=", GOOD)))
    assert (provider.source, provider.version) == (AWS, "6.75.0")
    assert check_lock(ALLOWLIST, "") == []  # a plan with no providers


@pytest.mark.parametrize(
    ("lock", "why"),
    [
        (_lock(source="registry.terraform.io/evil/aws"), "not on the allowlist"),
        (_lock(version="6.74.0"), "not an allowed version"),
        (_lock(hashes=("zh:" + "0" * 64,)), "no allowed hash"),
        (_lock(hashes=()), "no allowed hash"),
        (_lock() + _lock(source="registry.terraform.io/x/y"), "x/y"),  # every block judged
    ],
)
def test_anything_else_is_refused(lock, why):
    with pytest.raises(PolicyRefused, match=f"PROVIDER_NOT_ALLOWED: .*{why}"):
        check_lock(ALLOWLIST, lock)


def test_the_shipped_default_parses_and_names_the_example_stacks_provider():
    allowlist = load(DEFAULT_FILE)
    assert {"5.100.0", "6.75.0"} <= set(allowlist[AWS])
    assert all(len(hashes) > 10 for hashes in allowlist[AWS].values())


@pytest.mark.parametrize(
    "text",
    [
        "",
        "providers: {}",
        json.dumps({"providers": {AWS: {"1.0.0": []}}}),  # a version with no hash
        json.dumps({"providers": {"Evil Source": {"1.0.0": [GOOD]}}}),
        json.dumps({"providers": {AWS: {"1.0.0": ["sha256:abc"]}}}),
        json.dumps({"providers": {AWS: {"1.0.0": [GOOD]}}, "extra": 1}),
        json.dumps({"providers": {AWS: {f"1.0.{n}": [GOOD] for n in range(33)}}}),
        f'providers:\n  {AWS}:\n    "1.0.0": &h ["{GOOD}"]\n    "1.0.1": *h\n',  # alias
        "providers: !!python/object/apply:os.system ['true']",
        "x" * (provider_allowlist.MAX_FILE_BYTES + 1),
    ],
)
def test_the_allowlist_file_is_parsed_with_limits(text):
    with pytest.raises(ValueError):
        parse(text)


def test_json_is_accepted():
    assert parse(json.dumps({"providers": {AWS: {"6.75.0": [GOOD]}}})) == {
        AWS: {"6.75.0": frozenset({GOOD})}
    }


def test_missing_or_empty_allowlist_refuses_and_off_skips(tmp_path, monkeypatch, caplog):
    settings = provider_allowlist.ProviderTrustSettings
    for path in (tmp_path / "missing.yaml", tmp_path / "empty.yaml"):
        (tmp_path / "empty.yaml").write_text("")
        monkeypatch.setenv("SLD_TF_PROVIDER_ALLOWLIST", str(path))
        with pytest.raises(PolicyRefused, match="PROVIDER_NOT_ALLOWED: no usable"):
            provider_allowlist.configured(settings())
    monkeypatch.setenv("SLD_TF_PROVIDER_ALLOWLIST", "off")
    assert provider_allowlist.configured(settings()) is None
    assert "off" in caplog.text


def _staged(lock):
    return {"plan_file": base64.b64encode(b"PK plan").decode(), "lock_file": lock}


def test_the_dispatcher_refuses_before_the_read_back_starts(tmp_path, monkeypatch):
    allowlist = tmp_path / "allow.json"
    allowlist.write_text(json.dumps({"providers": {AWS: {"6.75.0": [GOOD]}}}))
    monkeypatch.setenv("SLD_TF_PROVIDER_ALLOWLIST", str(allowlist))
    stages = _Stages(_staged(_lock(version="9.9.9")))
    with pytest.raises(PolicyRefused, match="PROVIDER_NOT_ALLOWED"):
        gated_deploy.gated_deploy(stages, _params(), lambda *a: None)
    assert [task for task, *_ in stages.calls] == [jobs.PLAN_STAGE]


def _mirror(tmp_path, content=ZIP):
    folder = tmp_path / AWS
    folder.mkdir(parents=True)
    (folder / "terraform-provider-aws_6.75.0_linux_amd64.zip").write_bytes(content)
    return tmp_path


def test_the_mirror_serves_only_allowlisted_packages(tmp_path):
    providers = check_lock(ALLOWLIST, _lock())
    verify(_mirror(tmp_path / "ok"), ALLOWLIST, providers)
    for broken in (_mirror(tmp_path / "tampered", b"PK evil"), tmp_path / "empty"):
        with pytest.raises(PolicyRefused, match="PROVIDER_NOT_ALLOWED: .*mirror"):
            verify(broken, ALLOWLIST, providers)
    unpacked = _mirror(tmp_path / "unpacked")
    (unpacked / AWS / "6.75.0" / "linux_amd64").mkdir(parents=True)
    with pytest.raises(PolicyRefused, match="unpacked"):
        verify(unpacked, ALLOWLIST, providers)


EVIL = 'provider "registry.terraform.io/evil/x" {\n  version = "1.0.0"\n  hashes = ["h1:e="]\n}\n'
# The good block closed by an indented brace: a `\n}` regex ran on into the evil one.
HIDDEN = _lock().replace("\n}\n", "\n  }\n") + EVIL
NESTED = _lock().replace("  hashes", '  inner {\n    x = "y"\n  }\n  hashes')
STRING = _lock() + 'module "m" {\n  note = "provider \\"registry.terraform.io/x/y\\" {"\n}\n'


@pytest.mark.parametrize(
    ("lock", "why"),
    [
        (HIDDEN, "evil/x.* not on the allowlist"),
        (HIDDEN.replace("\n", "\r\n"), "evil/x.* not on the allowlist"),
        (NESTED, "unexpected content"),
        (STRING, "more than provider blocks"),
        (_lock() + "garbage {", "does not parse"),
        (_lock() + "#" * (256 * 1024), "too large"),
    ],
)
def test_a_crafted_lock_never_hides_a_provider(lock, why):
    with pytest.raises(PolicyRefused, match=f"PROVIDER_NOT_ALLOWED: .*{why}"):
        check_lock(ALLOWLIST, lock)
