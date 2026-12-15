# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""IaC tools see an allowlist of the worker env plus the job's own credentials."""

import os
from pathlib import Path

import pytest

from src.shared.security.vault import vault_encrypt
from src.worker.application import run_action as runner
from src.worker.providers.engines import ENGINES
from src.worker.tasks.helpers import run_dir

WORKER_SECRETS = {
    "OPENAI_API_KEY": "sk-x",
    "DB_PASSWORD": "pw",
    "SLD_SECRET_VAULT": "vault-key",
    "BROKER_PASSWD": "pw",
    "AWS_ACCESS_KEY_ID": "worker-key",
}
POD_IDENTITY = {"AWS_ROLE_ARN": "arn:pod", "AWS_WEB_IDENTITY_TOKEN_FILE": "/irsa/token"}


@pytest.fixture(autouse=True)
def worker_env(tmp_path, monkeypatch):
    monkeypatch.setattr(run_dir, "_WORK_ROOT", str(tmp_path))
    for key, value in {**WORKER_SECRETS, **POD_IDENTITY, "HTTPS_PROXY": "http://p"}.items():
        monkeypatch.setenv(key, value)


def tool_envs(params) -> list[dict]:
    envs = []

    def command(argv, channel, cwd=None, env=None):
        envs.append(env)
        return 0, []

    runner.run_action(ENGINES["terraform"], params, "plan", Path("/b"), command=command)
    assert envs
    return envs


def test_worker_secrets_never_reach_the_tools_job_credentials_do(params):
    custom = params.model_copy(
        update={"secreto": {"custom_provider_keyfile_json": "{'TOKEN': 'abc'}"}}
    )
    for env in tool_envs(custom):
        assert not set(WORKER_SECRETS) & set(env) and not set(POD_IDENTITY) & set(env)
        assert env["TOKEN"] == "abc" and env["HTTPS_PROXY"] == "http://p"
    assert "TOKEN" not in os.environ  # nothing outlives the job in the worker


def test_an_irsa_account_runs_as_the_pod_identity(params):
    irsa = params.model_copy(
        update={
            "stack_name": "aws_net",
            "secreto": {"default_region": "eu-west-1", "use_irsa": True},
        }
    )
    for env in tool_envs(irsa):
        assert env["AWS_ROLE_ARN"] == "arn:pod" and env["AWS_DEFAULT_REGION"] == "eu-west-1"
        assert "AWS_ACCESS_KEY_ID" not in env  # the worker's own key stays out


def test_an_aws_account_without_keys_or_irsa_gets_no_identity_at_all(params):
    bare = params.model_copy(
        update={"stack_name": "aws_net", "secreto": {"default_region": "eu-west-1"}}
    )
    for env in tool_envs(bare):
        assert not set(POD_IDENTITY) & set(env) and not set(WORKER_SECRETS) & set(env)
        assert "AWS_ACCESS_KEY_ID" not in env


def test_aws_account_extra_variables_reach_the_tools(params):
    encrypt = vault_encrypt(lambda value: value)
    aws = params.model_copy(
        update={
            "stack_name": "aws_queue",
            "secreto": {
                "default_region": "us-east-1",
                "extra_variables": {"PULUMI_CONFIG_PASSPHRASE": encrypt("phrase")},
            },
        }
    )
    for env in tool_envs(aws):
        assert env["PULUMI_CONFIG_PASSPHRASE"] == "phrase"
    assert "PULUMI_CONFIG_PASSPHRASE" not in os.environ


def test_a_gcp_key_names_the_project_and_an_account_variable_wins(params):
    from cryptography.fernet import Fernet

    from config.api import settings
    from src.worker.application.tool_env import job_credentials

    def enc(value: str) -> str:
        return Fernet(settings.SECRET_VAULT).encrypt(value.encode()).decode()

    key = enc(str({"type": "service_account", "project_id": "poc-123"}))
    gcp = params.model_copy(
        update={"stack_name": "gcp_bucket", "secreto": {"gcloud_keyfile_json": key}}
    )
    assert job_credentials(gcp)["GOOGLE_PROJECT"] == "poc-123"
    assert "GOOGLE_PROJECT" not in os.environ
    pinned = {"gcloud_keyfile_json": key, "extra_variables": {"GOOGLE_PROJECT": enc("other")}}
    assert job_credentials(gcp.model_copy(update={"secreto": pinned}))["GOOGLE_PROJECT"] == "other"
