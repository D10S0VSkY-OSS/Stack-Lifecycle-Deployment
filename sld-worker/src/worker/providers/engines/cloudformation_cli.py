# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Plan, apply and destroy one CloudFormation stack with boto3.

Runs as `python -m src.worker.providers.engines.cloudformation_cli`, so the
pipeline streams it like any other tool. Credentials come from the environment.
"""

import argparse
import json
import sys
import uuid
from pathlib import Path

import boto3
from botocore.exceptions import ClientError, WaiterError

WAIT = {"Delay": 10, "MaxAttempts": 720}  # up to two hours, like SLD_DEPLOY_TMOUT


def stack_exists(cfn, name: str) -> bool:
    try:
        stacks = cfn.describe_stacks(StackName=name)["Stacks"]
    except ClientError as err:
        if "does not exist" in str(err):
            return False
        raise
    return bool(stacks) and stacks[0]["StackStatus"] != "REVIEW_IN_PROGRESS"


def create_change_set(cfn, args) -> str | None:
    """Return the change set name, or None when there is nothing to change."""
    params = json.loads(Path(args.parameters).read_text())
    change_set = f"sld-{uuid.uuid4().hex[:12]}"
    request = {
        "StackName": args.stack,
        "ChangeSetName": change_set,
        "TemplateBody": Path(args.template).read_text(),
        "Parameters": [{"ParameterKey": k, "ParameterValue": str(v)} for k, v in params.items()],
        "Capabilities": args.capabilities,
        "Tags": [{"Key": k, "Value": v} for k, v in json.loads(args.tags).items()],
        "ChangeSetType": "UPDATE" if stack_exists(cfn, args.stack) else "CREATE",
    }
    if args.role_arn:
        request["RoleARN"] = args.role_arn
    cfn.create_change_set(**request)
    try:
        cfn.get_waiter("change_set_create_complete").wait(
            StackName=args.stack, ChangeSetName=change_set
        )
    except WaiterError as err:
        status = cfn.describe_change_set(StackName=args.stack, ChangeSetName=change_set)
        reason = status.get("StatusReason", "")
        if "didn't contain changes" in reason or "No updates" in reason:
            print("No changes.")
            cfn.delete_change_set(StackName=args.stack, ChangeSetName=change_set)
            return None
        raise SystemExit(f"Change set failed: {reason}") from err
    for change in cfn.describe_change_set(StackName=args.stack, ChangeSetName=change_set)[
        "Changes"
    ]:
        rc = change["ResourceChange"]
        print(f"{rc['Action']:<8} {rc['LogicalResourceId']} ({rc['ResourceType']})")
    return change_set


def drop_review_placeholder(cfn, name: str) -> None:
    """A CREATE change set leaves an empty REVIEW_IN_PROGRESS stack behind.

    Delete it by StackId and only while it is still in review, so a stack that a
    concurrent apply started creating is never touched.
    """
    for stack in cfn.describe_stacks(StackName=name)["Stacks"]:
        if stack["StackStatus"] == "REVIEW_IN_PROGRESS":
            cfn.delete_stack(StackName=stack["StackId"])
            # Deletion is asynchronous; apply must not find it half-deleted.
            cfn.get_waiter("stack_delete_complete").wait(
                StackName=stack["StackId"], WaiterConfig=WAIT
            )


def plan(cfn, args) -> None:
    creating = not stack_exists(cfn, args.stack)
    change_set = create_change_set(cfn, args)
    if change_set:
        cfn.delete_change_set(StackName=args.stack, ChangeSetName=change_set)
    if creating:
        drop_review_placeholder(cfn, args.stack)


def apply(cfn, args) -> None:
    creating = not stack_exists(cfn, args.stack)
    change_set = create_change_set(cfn, args)
    if change_set:
        cfn.execute_change_set(StackName=args.stack, ChangeSetName=change_set)
        waiter = "stack_create_complete" if creating else "stack_update_complete"
        cfn.get_waiter(waiter).wait(StackName=args.stack, WaiterConfig=WAIT)
    # Written on "No changes" too: the worker publishes this file, and a missing one
    # would replace the stack's outputs with none.
    stack = cfn.describe_stacks(StackName=args.stack)["Stacks"][0]
    outputs = {o["OutputKey"]: o["OutputValue"] for o in stack.get("Outputs", [])}
    Path(args.outputs_file).write_text(json.dumps(outputs))
    print(f"Stack {args.stack} is {stack['StackStatus']}")


def destroy(cfn, args) -> None:
    if not stack_exists(cfn, args.stack):
        print(f"Stack {args.stack} does not exist.")
        return
    cfn.delete_stack(StackName=args.stack, **({"RoleARN": args.role_arn} if args.role_arn else {}))
    cfn.get_waiter("stack_delete_complete").wait(StackName=args.stack, WaiterConfig=WAIT)
    print(f"Stack {args.stack} deleted.")


ACTIONS = {"plan": plan, "apply": apply, "destroy": destroy}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sld-cloudformation")
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--stack", required=True)
    parser.add_argument("--template", required=True)
    parser.add_argument("--parameters", required=True)
    parser.add_argument("--capabilities", nargs="*", default=[])
    parser.add_argument("--tags", default="{}")
    parser.add_argument("--role-arn", default="")
    parser.add_argument("--outputs-file", required=True)
    args = parser.parse_args(argv)
    try:
        ACTIONS[args.action](boto3.client("cloudformation"), args)
    except (ClientError, WaiterError) as err:
        print(f"CloudFormation error: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
