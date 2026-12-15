#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A multi-tenant walkthrough through /api/v2, against LocalStack. Re-runnable.

Signs in, then in one workspace: a project, an
environment, a LocalStack AWS account bound to them, eight stacks (the read-only
aws_vpc_poc from GitHub, the S3 example and the same on OpenTofu, a Terragrunt unit
run by Terraform and the same run by OpenTofu, an SQS queue on Pulumi, an S3 bucket
and SQS queue on CloudFormation and an SQS queue and S3 bucket on CDK), the
allowed-regions OPA policy, one deployment applied per engine, one refused by that
policy and a schedule that plans the first.

    SLD_PASSWORD=... ./play-with-sld/seed-v2-workspace.py
Env: SLD_URL (default http://localhost:8030), SLD_USER (default admin), SLD_PASSWORD,
SLD_SEED_PREFIX (default sldmt-: every bucket and deployment name starts with it).
"""

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
import urllib.error
import urllib.request
import uuid

URL = os.getenv("SLD_URL", "http://localhost:8030").rstrip("/")
PREFIX = os.getenv("SLD_SEED_PREFIX", "sldmt-")
WS = f"{URL}/api/v2/workspaces/demo-mt"
LOCALSTACK = "http://localstack:4566"
TERRAGRUNT_VERSION = "0.77.22"
# Pulumi state in the bucket the `artifacts` deployment creates, so it runs after it.
PULUMI_BACKEND = (
    f"s3://{PREFIX}artifacts?endpoint={LOCALSTACK}&s3ForcePathStyle=true&region=us-east-1"
)
# Exported by the worker for every job of the account. Dummy, LocalStack-only.
ACCOUNT_VARIABLES = {"AWS_ENDPOINT_URL": LOCALSTACK, "PULUMI_CONFIG_PASSPHRASE": "localstack-only"}
DONE = {"SUCCESS", "FAILURE", "REVOKED"}
STACKS = [
    {"name": "aws-vpc-poc", "git_repo": "https://github.com/D10S0VSkY-OSS/aws_vpc_poc.git",
     "branch": "main", "tf_version": "1.6.5", "description": "VPC proof of concept (read-only)",
     # Unpinned upstream, and it sets enable_classiclink (gone in aws 5.0): SLD pins it.
     "engine_options": {"provider_versions": {"hashicorp/aws": "4.67.0"}}},
    {"name": "aws-s3-bucket", "git_repo": "git://git-examples/sld-examples.git",
     "branch": "main", "project_path": "s3-bucket", "tf_version": "1.6.5",
     "description": "S3 bucket with versioning (LocalStack)"},
    {"name": "aws-s3-bucket-tofu", "git_repo": "git://git-examples/sld-examples.git",
     "branch": "main", "project_path": "s3-bucket", "iac_type": "tofu", "tf_version": "1.13.11",
     "description": "S3 bucket with versioning on OpenTofu (LocalStack)"},
    {"name": "aws-cloudformation-s3", "git_repo": "git://git-examples/sld-examples.git",
     "branch": "main", "project_path": "cloudformation-s3", "iac_type": "cloudformation",
     "description": "S3 bucket and SQS queue on CloudFormation (LocalStack)"},
    {"name": "aws-tg-s3-logs", "git_repo": "git://git-examples/sld-examples.git",
     "branch": "main", "project_path": "terragrunt-s3", "iac_type": "terragrunt",
     "tf_version": TERRAGRUNT_VERSION, "engine_options": {"tf_version": "1.6.5"},
     "description": "Terragrunt unit: S3 logs bucket, run by Terraform (LocalStack)"},
    # Same unit, OpenTofu as Terragrunt's binary (TG_TF_PATH, set by the worker).
    {"name": "aws-tg-s3-logs-tofu", "git_repo": "git://git-examples/sld-examples.git",
     "branch": "main", "project_path": "terragrunt-s3", "iac_type": "terragrunt",
     "tf_version": TERRAGRUNT_VERSION,
     "engine_options": {"tf_binary": "tofu", "tf_version": "1.13.11"},
     "description": "Terragrunt unit: S3 logs bucket, run by OpenTofu (LocalStack)"},
    {"name": "aws-pulumi-sqs", "git_repo": "git://git-examples/sld-examples.git",
     "branch": "main", "project_path": "pulumi-sqs", "iac_type": "pulumi",
     "tf_version": "3.279.0",
     "engine_options": {"backend_url": PULUMI_BACKEND, "secrets_provider": "passphrase"},
     "description": "Pulumi YAML: SQS queue (LocalStack)"},
    # The worker bootstraps CDK on each apply: a recreated LocalStack has no toolkit.
    {"name": "aws-cdk-sqs", "git_repo": "git://git-examples/sld-examples.git",
     "branch": "main", "project_path": "cdk-sqs", "iac_type": "cdk", "tf_version": "2.1149.0",
     "description": "SQS queue and S3 bucket on AWS CDK, Python (LocalStack)",
     "engine_options": {"bootstrap": True}},
]  # fmt: skip
# Deployments of the stacks above that are not S3 examples: name -> (stack, path, variables).
ENGINE_DEPLOYMENTS = {
    "tg-logs": ("aws-tg-s3-logs", "terragrunt-s3", {"bucket_prefix": f"{PREFIX}tg", "team": "platform"}),
    "tg-tofu-logs": ("aws-tg-s3-logs-tofu", "terragrunt-s3",
                     {"bucket_prefix": f"{PREFIX}tg-tofu", "team": "platform"}),
    "pulumi-jobs": ("aws-pulumi-sqs", "pulumi-sqs", {"queueName": f"{PREFIX}pulumi-jobs"}),
    "cfn-artifacts": ("aws-cloudformation-s3", "cloudformation-s3",
                      {"BucketName": f"{PREFIX}cfn-artifacts", "QueueName": f"{PREFIX}cfn-jobs"}),
    "cdk-jobs": ("aws-cdk-sqs", "cdk-sqs",
                 {"queue_name": f"{PREFIX}cdk-jobs", "bucket_name": f"{PREFIX}cdk-artifacts"}),
}  # fmt: skip


def call(method: str, url: str, token: str, body=None, key: str | None = None):
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    if key:
        headers["Idempotency-Key"] = key
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, method=method, data=data, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.status, json.loads(response.read() or b"null")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"null")


def login() -> str:
    body = {"username": os.getenv("SLD_USER", "admin"), "password": os.environ["SLD_PASSWORD"]}
    status, reply = call("POST", f"{URL}/api/v2/auth/token", "", body)
    if status != 200:
        sys.exit(f"login failed: {status} {reply}")
    return reply["access_token"]


def ensure(token: str, path: str, body: dict, match) -> dict:
    """The first item of `path` matching, else a new one from `body`."""
    _, page = call("GET", f"{WS}{path}?limit=200", token)
    items = page["items"] if isinstance(page, dict) else page  # opa-policies is a plain list
    found = next((item for item in items if match(item)), None)
    if found:
        return found
    status, created = call("POST", f"{WS}{path}", token, body)
    print(f"POST {path}: {status}")
    if status != 201:
        sys.exit(f"{path}: {status} {created}")
    return created


def workspace(token: str) -> None:
    status, _ = call("GET", WS, token)
    if status == 404:
        status, reply = call("POST", f"{URL}/api/v2/workspaces", token, {"name": "Demo MT", "slug": "demo-mt"})
        print(f"workspace demo-mt: {status}")


def cloud_account(token: str, project: dict, environment: dict) -> dict:
    binding = {"project": project["id"], "environment": environment["id"]}
    body = {
        "provider": "aws", "name": "localstack", "region": "us-east-1",
        "credentials": {"access_key_id": "test", "secret_access_key": "test"},  # LocalStack dummies
        "variables": ACCOUNT_VARIABLES, "bindings": [binding],
    }  # fmt: skip
    account = ensure(token, "/cloud-accounts", body, lambda a: a["name"] == "localstack")
    if set(ACCOUNT_VARIABLES) - set(account.get("variable_names") or []):
        # A PATCH replaces every variable: send them all.
        status, account = call("PATCH", f"{WS}/cloud-accounts/{account['id']}", token,
                               {"variables": ACCOUNT_VARIABLES})
        print(f"PATCH localstack variables: {status}")
    return account


def pinned(token: str, found: dict, stack: dict) -> None:
    """A stack seeded before its engine options existed gets them now."""
    wanted = stack.get("engine_options", {})
    if wanted and found.get("engine_options") != wanted:
        status, _ = call("PATCH", f"{WS}/stacks/{found['id']}", token, {"engine_options": wanted})
        print(f"PATCH {stack['name']} engine_options: {status}")


def region_policy(token: str) -> dict:
    _, examples = call("GET", f"{WS}/opa-policy-examples", token)
    example = next(e for e in examples if e["key"] == "allowed-regions")
    body = {"name": "allowed-regions", "description": example["description"], "rego": example["rego"]}
    return ensure(token, "/opa-policies", body, lambda p: p["name"] == "allowed-regions")


def wait(token: str, task_id: str) -> str:
    deadline = time.time() + 900
    while time.time() < deadline:
        _, task = call("GET", f"{WS}/tasks/{task_id}", token)
        if task.get("state") in DONE:
            return task["state"]
        time.sleep(5)
    return "TIMEOUT"


def deployment(token: str, name: str, region: str, project: dict, environment: dict,
               stack: str = "aws-s3-bucket", path: str = "s3-bucket", variables=None):
    body = {
        "name": f"{PREFIX}{name}", "stack": stack, "project": project["slug"],
        "environment": environment["id"], "project_path": path,
        "variables": variables or {"bucket_name": f"{PREFIX}{name}", "region": region},
    }  # fmt: skip
    _, page = call("GET", f"{WS}/deployments?limit=200", token)
    found = next((d for d in page["items"] if d["name"] == body["name"]), None)
    if found:
        return 200, found
    return call("POST", f"{WS}/deployments", token, body)


def scenario(token: str) -> None:
    workspace(token)
    project = ensure(token, "/projects", {"name": "Platform", "slug": "platform"}, lambda p: p["slug"] == "platform")
    environment = ensure(token, "/environments", {"name": "dev", "slug": "dev"}, lambda e: e["slug"] == "dev")
    print("account", cloud_account(token, project, environment)["status"])
    for stack in STACKS:
        found = ensure(token, "/stacks", stack | {"projects": [project["slug"]]}, lambda s, n=stack["name"]: s["name"] == n)
        pinned(token, found, stack)
    region_policy(token)
    status, applied = deployment(token, "artifacts", "us-east-1", project, environment)
    print(f"artifacts: {status}", wait(token, applied["task_id"]) if applied.get("task_id") else applied)
    status, tofu = deployment(token, "tofu-artifacts", "us-east-1", project, environment, "aws-s3-bucket-tofu")
    print(f"tofu-artifacts: {status}", wait(token, tofu["task_id"]) if tofu.get("task_id") else tofu)
    for name, (stack, path, variables) in ENGINE_DEPLOYMENTS.items():
        status, row = deployment(token, name, "", project, environment, stack, path, variables)
        print(f"{name}: {status}", wait(token, row["task_id"]) if row.get("task_id") else row)
    status, refused = deployment(token, "mumbai", "ap-south-1", project, environment)
    print(f"mumbai (ap-south-1) at creation: {status} {refused.get('error', {}).get('code')}")
    moved_away(token, project, environment)
    schedule(token, applied)


def moved_away(token: str, project: dict, environment: dict) -> None:
    """An existing deployment moved to a refused region: the refusal stays on its record."""
    _, row = deployment(token, "logs", "us-east-1", project, environment)
    if row.get("task_id"):
        wait(token, row["task_id"])
    one = f"{WS}/deployments/{row['id']}"
    call("PATCH", one, token, {"variables": {"bucket_name": f"{PREFIX}logs", "region": "ap-south-1"}})
    status, reply = call("POST", f"{one}/applies", token, key=f"seed-{uuid.uuid4()}")
    print(f"logs moved to ap-south-1, apply: {status} {reply.get('error', {}).get('code')}")


def schedule(token: str, applied: dict) -> None:
    """A daily plan whose first run is due in about three minutes (the minimum interval is 3 h)."""
    _, schedules = call("GET", f"{WS}/schedules?limit=200", token)
    if schedules["items"]:
        return
    first = datetime.now(timezone.utc) + timedelta(minutes=3)
    body = {"action": "plan", "cron": f"{first.minute} {first.hour} * * *", "deployment_id": int(applied["id"])}
    status, created = call("POST", f"{WS}/schedules", token, body)
    print(f"schedule {body['cron']} UTC: {status} next {created.get('next_run_at')}")


def main() -> None:
    sys.stdout.reconfigure(line_buffering=True)
    scenario(login())


if __name__ == "__main__":
    main()
