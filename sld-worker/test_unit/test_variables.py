# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What each engine reports as deploy variables, and where it writes their values."""

import json

from src.worker.helpers.hcl2_to_json import remove_interpolations
from src.worker.providers.engines import ENGINES


def test_terraform_variables_keep_the_legacy_shape(params, workspace):
    (workspace.path / "variables.tf").write_text(
        'variable "cidr" {\n  type = string\n  default = "10.0.0.0/16"\n}\n'
    )
    found = ENGINES["terraform"].discover_variables(params, workspace)
    assert found == {"variable": {"cidr": {"type": "string", "default": "10.0.0.0/16"}}}


def test_terraform_writes_tfvars_json(params, workspace):
    ENGINES["terraform"].write_variables(params, workspace)
    assert json.loads((workspace.path / "vpc.tfvars.json").read_text()) == params.variables


def test_cloudformation_parameters_with_short_tags(params, workspace):
    (workspace.path / "template.yaml").write_text(
        "Parameters:\n  Env:\n    Type: String\n    Default: dev\n"
        "Resources:\n  B:\n    Type: AWS::S3::Bucket\n    Properties:\n"
        "      BucketName: !Sub '${Env}-b'\n      Tags: !If [c, [], !Ref AWS::NoValue]\n"
    )
    found = ENGINES["cloudformation"].discover_variables(params, workspace)
    assert found["variable"]["Env"] == {"type": "String", "default": "dev", "description": ""}


def test_pulumi_config_schema(params, workspace):
    (workspace.path / "Pulumi.yaml").write_text(
        "name: net\nruntime: python\nconfig:\n  cidr:\n    type: string\n    default: 10.0.0.0/16\n"
    )
    found = ENGINES["pulumi"].discover_variables(params, workspace)
    assert found == {"variable": {"cidr": {"type": "string", "default": "10.0.0.0/16"}}}


def test_pulumi_variables_go_to_a_namespaced_config_file(params, workspace):
    (workspace.path / "Pulumi.yaml").write_text("name: net\nruntime: python\n")
    tuned = params.model_copy(update={"variables": {"cidr": "x", "aws:region": "eu-west-1"}})
    ENGINES["pulumi"].write_variables(tuned, workspace)
    text = (workspace.path / ".sld-pulumi-config.yaml").read_text()
    assert "net:cidr: x" in text and "aws:region: eu-west-1" in text


def test_cdk_context_merges_variables(params, workspace):
    (workspace.path / "cdk.json").write_text(json.dumps({"app": "x", "context": {"env": "dev"}}))
    (workspace.path / "cdk.context.json").write_text(json.dumps({"cached": 1}))
    found = ENGINES["cdk"].discover_variables(params, workspace)
    assert found == {"variable": {"env": {"default": "dev"}}}
    ENGINES["cdk"].write_variables(params, workspace)
    context = json.loads((workspace.path / "cdk.json").read_text())["context"]
    assert context == {"env": "dev", "cidr": "10.0.0.0/16"}
    assert json.loads((workspace.path / "cdk.context.json").read_text()) == {"cached": 1}


def test_variables_keep_braces_of_values(params, workspace):
    (workspace.path / "variables.tf").write_text(
        'variable "code" {\n  type = string\n  validation {\n'
        '    condition     = can(regex("^[a-z]{2,8}$", var.code))\n'
        '    error_message = "2-8 lowercase letters."\n  }\n}\n'
    )
    found = ENGINES["terraform"].discover_variables(params, workspace)["variable"]
    validation = found["code"]["validation"]
    block = validation[0] if isinstance(validation, list) else validation
    assert '"^[a-z]{2,8}$"' in block["condition"]


def test_hcl2_wrappers_are_dropped_but_value_braces_kept():
    parsed = {
        "condition": '${can(regex("^[a-z]{2,8}$", var.code))}',
        "type": '${object({"name": "string"})}',
        "default": "prefix-${local.x}",
    }
    assert remove_interpolations(parsed) == {
        "condition": 'can(regex("^[a-z]{2,8}$", var.code))',
        "type": 'object({"name": "string"})',
        "default": "prefix-local.x",
    }
