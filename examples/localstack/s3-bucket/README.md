# s3-bucket

Terraform / OpenTofu stack that creates one S3 bucket with versioning enabled. The
provider is LocalStack only: dummy keys (`test`), path-style S3, checks skipped,
and the endpoints for dynamodb, iam, lambda, logs, s3, sqs and sts overridden to
`localstack_endpoint`.

## Resources

- `aws_s3_bucket.this`: name `var.bucket_name`, tags `Environment` and
  `ManagedBy=sld`.
- `aws_s3_bucket_versioning.this`: versioning status `Enabled` on that bucket.

## Inputs

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `bucket_name` | string | required | Bucket name; validated against `^[a-z0-9][a-z0-9.-]{2,62}$` (3-63 lowercase letters, digits, dots or hyphens) |
| `environment` | string | `dev` | Value of the `Environment` tag |
| `localstack_endpoint` | string | `http://localstack:4566` | Endpoint used for every AWS service |
| `region` | string | `us-east-1` | AWS region of the provider |

## Outputs

| Name | Description |
|------|-------------|
| `bucket_arn` | ARN of the bucket |

## Topology

```mermaid
flowchart LR
    P["AWS provider (dummy keys)"]
    LS["LocalStack at http://localstack:4566"]
    B["S3 bucket"]
    V["Versioning: Enabled"]
    P -->|"endpoint localstack_endpoint"| LS
    LS --> B
    V -->|"configures"| B
    B -->|"output bucket_arn"| O["bucket_arn"]
```

## Deploy on LocalStack with kiboUp Cloudstack AI

The local demo serves this directory from `git://git-examples/sld-examples.git`
(branch `main`) with `project_path = s3-bucket`.

1. Create a stack in kiboUp Cloudstack AI (Terraform or OpenTofu engine) pointing at that
   repository, branch `main`, project path `s3-bucket`.
2. Create a deployment with the required variable `bucket_name`.
3. Run plan, review it, then apply.

The engine reaches LocalStack through `localstack_endpoint`.
