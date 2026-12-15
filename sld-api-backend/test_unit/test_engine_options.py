# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A stack picks its IaC engine and options; every worker payload carries them."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from src.shared.contracts.tasks import DeployParams, DownloadGitRepoParams
from src.stacks.domain.stacks import StackCreate
from src.stacks.infrastructure.repositories import update_stack

STACK = {
    "stack_name": "aws_vpc",
    "git_repo": "https://github.com/org/repo.git",
    "description": "vpc",
}
DEPLOY = {
    "git_repo": "https://github.com/org/repo.git",
    "name": "vpc",
    "stack_name": "aws_vpc",
    "environment": "dev",
    "squad": "squad1",
    "branch": "main",
    "iac_type": "terraform",
    "version": "1.9.0",
    "secreto": {},
}


@pytest.mark.parametrize("iac_type", ["cloudformation", "pulumi", "cdk", "terragrunt"])
def test_stack_accepts_every_worker_engine(iac_type):
    options = {"flags": {"all": True}}
    stack = StackCreate(**STACK, iac_type=iac_type, engine_options=options)
    assert stack.iac_type == iac_type and stack.engine_options == options


def test_stack_rejects_an_unknown_engine():
    with pytest.raises(ValidationError):
        StackCreate(**STACK, iac_type="chef")


def test_terraform_payloads_are_unchanged_by_default():
    assert StackCreate(**STACK).engine_options == {}
    assert DeployParams(**DEPLOY).model_dump()["engine_options"] == {}
    git = DownloadGitRepoParams(
        **{k: DEPLOY[k] for k in list(DEPLOY)[:6]}, project_path="", workspace_id="w"
    )
    assert git.iac_type == "terraform" and git.engine_options == {}


@pytest.mark.parametrize(
    ("sent", "stored"), [({}, {"flags": {"all": True}}), ({"engine_options": {}}, {})]
)
def test_stack_update_keeps_options_a_client_did_not_send(sent, stored):
    row = SimpleNamespace(engine_options={"flags": {"all": True}})
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = row
    stack = StackCreate(**STACK, iac_type="terragrunt", **sent)
    update_stack(db, stack, 1, 1, "u", "t", "{}", "[]", ["*"])
    assert row.engine_options == stored


def test_engine_options_travel_in_the_task_payload():
    options = {"backend_url": "s3://state"}
    payload = DeployParams(**DEPLOY | {"iac_type": "pulumi", "engine_options": options})
    assert payload.model_dump()["engine_options"] == options
