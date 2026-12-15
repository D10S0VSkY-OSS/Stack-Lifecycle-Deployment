# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import json
from types import SimpleNamespace

import boto3
from botocore.stub import Stubber

from src.worker.providers.engines import cloudformation_cli
from src.worker.providers.engines.cloudformation_cli import drop_review_placeholder


def test_only_the_review_placeholder_is_deleted_by_id():
    cfn = boto3.client(
        "cloudformation", region_name="us-east-1", aws_access_key_id="t", aws_secret_access_key="t"
    )
    stub = Stubber(cfn)
    stack = {"StackName": "s", "CreationTime": "2026-01-01T00:00:00Z"}
    stub.add_response(
        "describe_stacks",
        {
            "Stacks": [
                {**stack, "StackId": "arn:review", "StackStatus": "REVIEW_IN_PROGRESS"},
                {**stack, "StackId": "arn:live", "StackStatus": "CREATE_IN_PROGRESS"},
            ]
        },
        {"StackName": "s"},
    )
    stub.add_response("delete_stack", {}, {"StackName": "arn:review"})
    done = {**stack, "StackId": "arn:review", "StackStatus": "DELETE_COMPLETE"}
    stub.add_response("describe_stacks", {"Stacks": [done]}, {"StackName": "arn:review"})
    with stub:
        drop_review_placeholder(cfn, "s")
    stub.assert_no_pending_responses()


def test_apply_writes_stack_outputs(monkeypatch, tmp_path):
    cfn = boto3.client(
        "cloudformation", region_name="us-east-1", aws_access_key_id="t", aws_secret_access_key="t"
    )
    monkeypatch.setattr(cloudformation_cli, "stack_exists", lambda *_: True)
    monkeypatch.setattr(cloudformation_cli, "create_change_set", lambda *_: "cs")
    stub = Stubber(cfn)
    stack = {
        "StackName": "s",
        "CreationTime": "2026-01-01T00:00:00Z",
        "StackStatus": "UPDATE_COMPLETE",
    }
    stub.add_response("execute_change_set", {}, {"StackName": "s", "ChangeSetName": "cs"})
    stub.add_response("describe_stacks", {"Stacks": [stack]}, {"StackName": "s"})  # waiter
    outputs = [{"OutputKey": "Bucket", "OutputValue": "b-1"}]
    stub.add_response(
        "describe_stacks", {"Stacks": [{**stack, "Outputs": outputs}]}, {"StackName": "s"}
    )
    target = tmp_path / "out.json"
    with stub:
        cloudformation_cli.apply(cfn, SimpleNamespace(stack="s", outputs_file=str(target)))
    assert json.loads(target.read_text()) == {"Bucket": "b-1"}


def test_apply_without_changes_still_writes_the_stack_outputs(monkeypatch, tmp_path):
    """A missing file would publish no outputs and wipe the deployment's."""
    cfn = boto3.client(
        "cloudformation", region_name="us-east-1", aws_access_key_id="t", aws_secret_access_key="t"
    )
    monkeypatch.setattr(cloudformation_cli, "stack_exists", lambda *_: True)
    monkeypatch.setattr(cloudformation_cli, "create_change_set", lambda *_: None)  # No changes.
    stub = Stubber(cfn)
    stack = {
        "StackName": "s",
        "CreationTime": "2026-01-01T00:00:00Z",
        "StackStatus": "CREATE_COMPLETE",
        "Outputs": [{"OutputKey": "QueueUrl", "OutputValue": "http://q"}],
    }
    stub.add_response("describe_stacks", {"Stacks": [stack]}, {"StackName": "s"})
    target = tmp_path / "out.json"
    with stub:
        cloudformation_cli.apply(cfn, SimpleNamespace(stack="s", outputs_file=str(target)))
    assert json.loads(target.read_text()) == {"QueueUrl": "http://q"}
