# dynamodb-table

Terraform / OpenTofu stack that creates one on-demand DynamoDB table with a string
partition key `pk` and a string sort key `sk`. The AWS provider is wired to
LocalStack only: dummy keys (`test`), path-style S3, credential and account checks
skipped, and the endpoints for dynamodb, iam, lambda, logs, s3, sqs and sts all
overridden to `localstack_endpoint`.

## Resources

- `aws_dynamodb_table.this`: name `var.table_name`, billing mode
  `PAY_PER_REQUEST`, hash key `pk` (S), range key `sk` (S).

## Inputs

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `table_name` | string | required | Name of the DynamoDB table |
| `localstack_endpoint` | string | `http://localstack:4566` | Endpoint used for every AWS service |
| `region` | string | `us-east-1` | AWS region of the provider |

## Outputs

| Name | Description |
|------|-------------|
| `table_arn` | ARN of the table |

## Topology

```mermaid
flowchart LR
    P["AWS provider (dummy keys)"]
    LS["LocalStack at http://localstack:4566"]
    T["DynamoDB table (pk, sk; on-demand)"]
    P -->|"endpoint localstack_endpoint"| LS
    LS --> T
    T -->|"output table_arn"| O["table_arn"]
```

## Deploy on LocalStack with kiboUp Cloudstack AI

The local demo serves this directory from `git://git-examples/sld-examples.git`
(branch `main`) with `project_path = dynamodb-table`.

1. Create a stack in kiboUp Cloudstack AI (Terraform or OpenTofu engine) pointing at that
   repository, branch `main`, project path `dynamodb-table`.
2. Create a deployment with the required variable `table_name`.
3. Run plan, review it, then apply.

The engine reaches LocalStack through `localstack_endpoint`; override it only if
LocalStack is not at `http://localstack:4566`.
