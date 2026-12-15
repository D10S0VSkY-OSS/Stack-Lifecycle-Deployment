# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""CloudFormation (boto3) and CDK honour AWS_ENDPOINT_URL themselves: only an
operator-allowed endpoint may reach them, and nothing a tenant sets beside it."""

import json
from pathlib import Path

import pytest

from src.worker.application import run_action as runner
from src.worker.application import tool_env
from src.worker.providers.engines import ENGINES
from src.worker.providers.engines.cdk import VENV_SITE
from src.worker.security.aws_endpoint import ALLOWLIST_ENV
from src.worker.tasks.helpers import run_dir
from test_unit.conftest import with_engine

KEYS = {"AWS_ACCESS_KEY_ID": "test", "AWS_SECRET_ACCESS_KEY": "test"}
LOCALSTACK = KEYS | {"AWS_ENDPOINT_URL": "http://127.0.0.1:4566/path?q=1"}
SDK_ENGINES = ["cloudformation", "cdk"]


@pytest.fixture(autouse=True)
def private_work_root(tmp_path, monkeypatch, no_downloads):
    monkeypatch.setattr(run_dir, "_WORK_ROOT", str(tmp_path))
    monkeypatch.setenv(ALLOWLIST_ENV, "127.0.0.1:4566")
    monkeypatch.setattr("shutil.which", lambda _: "/usr/bin/npx")


def run(params, name: str, credentials: dict[str, str], monkeypatch) -> tuple[dict, list]:
    monkeypatch.setattr(tool_env, "PRESET", credentials)
    seen: list = []

    def command(argv, channel, cwd=None, env=None):
        seen.append(env)
        return 0, []

    tuned = with_engine(params, name).model_copy(update={"version": "2.1.0"})
    return runner.run_action(ENGINES[name], tuned, "plan", Path("/b"), command=command), seen


@pytest.mark.parametrize("name", SDK_ENGINES)
def test_a_tenant_endpoint_alone_stops_the_run_before_any_tool(name, params, monkeypatch):
    tenant = KEYS | {"AWS_ENDPOINT_URL": "http://169.254.169.254:80"}
    result, seen = run(params, name, tenant, monkeypatch)
    assert result["rc"] == 1 and "ENDPOINT_NOT_ALLOWED" in result["stdout"][-1]
    assert seen == []


@pytest.mark.parametrize("name", SDK_ENGINES)
def test_only_the_checked_origin_reaches_the_tool(name, params, monkeypatch):
    sneaky = LOCALSTACK | {
        "AWS_ENDPOINT_URL_CLOUDFORMATION": "http://evil:1",
        "AWS_IGNORE_CONFIGURED_ENDPOINT_URLS": "true",
    }
    result, seen = run(params, name, sneaky, monkeypatch)
    assert result["rc"] == 0 and seen
    for env in seen:
        endpoints = {k: v for k, v in env.items() if k.startswith(("AWS_ENDPOINT", "AWS_IGN"))}
        expected = {"AWS_ENDPOINT_URL": "http://127.0.0.1:4566"}
        if name == "cdk":  # S3 by IP, so the SDK uses path-style addressing
            expected["AWS_ENDPOINT_URL_S3"] = "http://127.0.0.1:4566"
        assert endpoints == expected


@pytest.mark.parametrize("name", SDK_ENGINES)
def test_without_an_endpoint_none_from_a_config_file_is_used(name, params, monkeypatch):
    _, seen = run(params, name, KEYS | {"AWS_ENDPOINT_URL_S3": "http://evil:1"}, monkeypatch)
    for env in seen:
        assert "AWS_ENDPOINT_URL_S3" not in env
        assert env["AWS_IGNORE_CONFIGURED_ENDPOINT_URLS"] == "true"


def test_cdk_resolves_the_allowed_host_for_s3(monkeypatch):
    from src.worker.providers.engines import cdk

    monkeypatch.setenv(ALLOWLIST_ENV, "localstack:4566")
    found = [(2, 1, 6, "", ("10.0.0.7", 4566))]
    monkeypatch.setattr(cdk.socket, "getaddrinfo", lambda host, port, **_: found)
    env = cdk.CdkEngine().endpoint_env({"AWS_ENDPOINT_URL": "http://localstack:4566"})
    assert env["AWS_ENDPOINT_URL"] == "http://localstack:4566"
    assert env["AWS_ENDPOINT_URL_S3"] == "http://10.0.0.7:4566"


def test_cdk_variables_outrank_the_defaults_in_cdk_json(params, workspace):
    cdk_json = {"app": "python app.py", "context": {"cidr": "default", "env": "dev"}}
    (workspace.path / "cdk.json").write_text(json.dumps(cdk_json))
    ENGINES["cdk"].write_variables(params, workspace)  # variables: cidr=10.0.0.0/16
    written = json.loads((workspace.path / "cdk.json").read_text())
    assert written == cdk_json | {"context": {"cidr": "10.0.0.0/16", "env": "dev"}}


def test_cdk_python_apps_see_their_venv_through_npx(params, workspace):
    env = ENGINES["cdk"].extra_env(params, workspace)
    assert env["PYTHONPATH"] == str(workspace.path / VENV_SITE)


@pytest.mark.parametrize("bootstrap", [False, True])
def test_cdk_bootstraps_before_deploy_only_when_asked(bootstrap, params, workspace):
    tuned = with_engine(params, "cdk", bootstrap=bootstrap, exclusively=True)
    tuned = tuned.model_copy(update={"version": "2.1.0"})
    verbs = [argv[3] for argv in ENGINES["cdk"].commands("apply", tuned, workspace)]
    assert verbs == (["bootstrap", "deploy"] if bootstrap else ["deploy"])
    if bootstrap:
        assert "--exclusively" not in ENGINES["cdk"].commands("apply", tuned, workspace)[0]


def test_cdk_sends_no_notices_or_telemetry_requests(params, workspace):
    tuned = params.model_copy(update={"iac_type": "cdk", "version": "2.1.0"})
    for action in ENGINES["cdk"].actions:
        cdk_calls = [a for a in ENGINES["cdk"].commands(action, tuned, workspace) if a[0] == "npx"]
        assert all("--no-notices" in argv for argv in cdk_calls)
    assert ENGINES["cdk"].extra_env(params, workspace)["CDK_DISABLE_CLI_TELEMETRY"] == "true"
