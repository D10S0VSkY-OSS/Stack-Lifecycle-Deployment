# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""aws < 5 ignores AWS_ENDPOINT_URL: an operator-allowed endpoint is forced on every
`aws` provider of the root module through an override file; a tenant's alone is not."""

import os
from pathlib import Path

import hcl2
import pytest

from src.worker.application import run_action as runner
from src.worker.application import tool_env
from src.worker.providers.engines import ENGINES
from src.worker.providers.hashicorp.aws_endpoints import (
    ENDPOINTS_FILE,
    SERVICES,
    AwsProvidersUnreadable,
    write_endpoints,
)
from src.worker.security.aws_endpoint import ALLOWLIST_ENV
from src.worker.tasks.helpers import run_dir

LOCALSTACK = {"AWS_ACCESS_KEY_ID": "test", "AWS_ENDPOINT_URL": "http://localstack:4566"}
PROVIDERS = """
provider "aws" { region = "eu-west-1" }
provider "aws" {
  alias  = "use1"
  region = "us-east-1"
}
provider "google" { alias = "g" }
"""


@pytest.fixture(autouse=True)
def operator_allows_localstack(monkeypatch):
    monkeypatch.setenv(ALLOWLIST_ENV, "localstack:4566")


def _blocks(workspace) -> list[dict]:
    tree = hcl2.loads((workspace.path / ENDPOINTS_FILE).read_text())
    return [body for entry in tree["provider"] for body in entry.values()]


def test_every_aws_configuration_of_the_root_module_gets_the_endpoints(workspace):
    (workspace.path / "provider.tf").write_text(PROVIDERS)
    (workspace.path / "more.tf.json").write_text('{"provider": {"aws": [{"alias": "j"}]}}')
    (workspace.path / "x_override.tf").write_text('provider "aws" {\n  alias = "skip"\n}\n')
    write_endpoints(workspace, LOCALSTACK, "terraform")
    blocks = _blocks(workspace)
    assert [block.get("alias") for block in blocks] == [None, "j", "use1"]
    for block in blocks:
        assert block["skip_credentials_validation"] and block["s3_use_path_style"]
        assert block["skip_requesting_account_id"] and block["skip_metadata_api_check"]
        [endpoints] = block["endpoints"]
        assert endpoints == dict.fromkeys(SERVICES, "http://localstack:4566")


def test_only_the_allowed_origin_is_rendered_never_the_tenant_url(workspace):
    url = 'http://localstack:4566/x"}\nprovider "null" {${file("/etc/passwd")}'
    write_endpoints(workspace, {"AWS_ENDPOINT_URL": url}, "terraform")
    assert set(_blocks(workspace)[0]["endpoints"][0].values()) == {"http://localstack:4566"}


@pytest.mark.parametrize(
    ("tool", "aliases"), [("terraform", [None, "fromtf", "keep"]), ("tofu", [None, "keep", "t"])]
)
def test_tofu_also_reads_tofu_files_which_shadow_the_same_stem_tf(workspace, tool, aliases):
    (workspace.path / "p.tf").write_text('provider "aws" {\n  alias = "fromtf"\n}\n')
    (workspace.path / "p.tofu").write_text('provider "aws" {\n  alias = "t"\n}\n')
    (workspace.path / "q.tf").write_text('provider "aws" {\n  alias = "keep"\n}\n')
    (workspace.path / "x_override.tofu").write_text('provider "aws" {\n  alias = "no"\n}\n')
    write_endpoints(workspace, LOCALSTACK, tool)
    assert [block.get("alias") for block in _blocks(workspace)] == aliases


@pytest.mark.parametrize(
    "credentials",
    [
        {"AWS_ACCESS_KEY_ID": "AK"},  # real AWS: nothing to override
        {"AWS_ENDPOINT_URL": "http://attacker:4566"},  # the tenant's endpoint alone
        {"AWS_ENDPOINT_URL": "file://localstack:4566"},
    ],
)
def test_no_override_without_an_operator_allowed_endpoint(workspace, credentials):
    write_endpoints(workspace, credentials, "terraform")
    assert not (workspace.path / ENDPOINTS_FILE).exists()


def test_with_an_empty_allowlist_nothing_is_honoured(workspace, monkeypatch):
    monkeypatch.delenv(ALLOWLIST_ENV)
    write_endpoints(workspace, LOCALSTACK, "terraform")
    assert not (workspace.path / ENDPOINTS_FILE).exists()


@pytest.mark.parametrize(
    "files",
    [
        {"provider.tf": 'provider "aws" {\n  alias = "a\\"b"\n}\n'},  # not an identifier
        {"broken.tf": 'provider "aws" {'},
    ],
)
def test_an_unreadable_root_module_stops_the_run(workspace, files):
    for name, content in files.items():
        (workspace.path / name).write_text(content)
    with pytest.raises(AwsProvidersUnreadable):
        write_endpoints(workspace, LOCALSTACK, "terraform")
    assert not (workspace.path / ENDPOINTS_FILE).exists()


def test_a_symlinked_tf_file_is_never_read(workspace, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside") / "secret.tf"
    outside.write_text('provider "aws" {\n  alias = "leak"\n}\n')
    os.symlink(outside, workspace.path / "linked.tf")
    with pytest.raises(AwsProvidersUnreadable, match="linked.tf"):
        write_endpoints(workspace, LOCALSTACK, "terraform")


@pytest.mark.parametrize("engine", ["terraform", "tofu"])
def test_a_run_writes_the_override_before_the_tool_starts(engine, params, monkeypatch, tmp_path):
    monkeypatch.setattr(run_dir, "_WORK_ROOT", str(tmp_path))
    monkeypatch.setattr(tool_env, "PRESET", LOCALSTACK)
    work = Path(run_dir.base_dir(params.run_identity))
    seen = []

    def command(argv, channel, cwd=None, env=None):
        seen.append((work / ENDPOINTS_FILE).is_file())
        return 0, []

    result = runner.run_action(ENGINES[engine], params, "plan", Path("/b"), command=command)
    assert result["rc"] == 0 and seen and all(seen)
