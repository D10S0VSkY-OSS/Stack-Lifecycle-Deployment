# lambda-function

Terraform / OpenTofu stack that creates an IAM role for a Lambda function and,
only when enabled, the Python Lambda function itself. The code is the committed
`handler.zip` (built from `handler.py`, which returns status 200 and the body
`hello from LocalStack`). The provider is LocalStack only (dummy keys, checks
skipped, endpoints for dynamodb, iam, lambda, logs, s3, sqs and sts overridden).

LocalStack runs Lambda functions in Docker, so the function is off by default:
enable it only when the localstack container can reach a Docker daemon.

## Resources

- `aws_iam_role.lambda`: name `<function_name>-role`, assumable by
  `lambda.amazonaws.com`.
- `aws_lambda_function.this` (conditional, `count = 1` only when
  `create_function` is true): runtime `python3.12`, handler `handler.handler`,
  code from `handler.zip`, role `aws_iam_role.lambda`.

## Inputs

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `function_name` | string | required | Name of the function (also prefixes the role name) |
| `create_function` | bool | `false` | Create the Lambda function itself |
| `localstack_endpoint` | string | `http://localstack:4566` | Endpoint used for every AWS service |
| `region` | string | `us-east-1` | AWS region of the provider |

## Outputs

| Name | Description |
|------|-------------|
| `role_arn` | ARN of the IAM role |
| `function_arn` | ARN of the function, or null when `create_function` is false |

## Topology

```mermaid
flowchart LR
    P["AWS provider (dummy keys)"]
    LS["LocalStack at http://localstack:4566"]
    R["IAM role (trusts lambda.amazonaws.com)"]
    F["Lambda function (python3.12, only if create_function)"]
    Z["handler.zip (handler.handler)"]
    P -->|"endpoint localstack_endpoint"| LS
    LS --> R
    LS -.-> F
    F -->|"uses role"| R
    Z -->|"code"| F
```

## Deploy on LocalStack with kiboUp Cloudstack AI

The local demo serves this directory from `git://git-examples/sld-examples.git`
(branch `main`) with `project_path = lambda-function`.

1. Create a stack in kiboUp Cloudstack AI (Terraform or OpenTofu engine) pointing at that
   repository, branch `main`, project path `lambda-function`.
2. Create a deployment with the required variable `function_name`; set
   `create_function` to true only if LocalStack has Docker access.
3. Run plan, review it, then apply.

The engine reaches LocalStack through `localstack_endpoint`.
