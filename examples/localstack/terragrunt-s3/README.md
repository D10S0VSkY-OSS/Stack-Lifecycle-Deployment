# terragrunt-s3

Terragrunt single-unit stack wrapping a Terraform module that creates one S3
bucket named `<bucket_prefix>-logs`. `terragrunt.hcl` has no `remote_state` block:
kiboUp Cloudstack AI injects its own http backend. Deployment variables arrive as `TF_VAR_*`; the
`inputs` in `terragrunt.hcl` are the defaults. The provider is LocalStack only
(dummy keys, path-style S3, checks skipped, endpoints for dynamodb, iam, lambda,
logs, s3, sqs and sts overridden).

## Resources

- `aws_s3_bucket.logs`: bucket `<bucket_prefix>-logs`, tags `Team` and
  `ManagedBy=sld-terragrunt`.

## Inputs

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `bucket_prefix` | string | required | Prefix of the bucket name (`-logs` is appended) |
| `team` | string | `platform` (set in `terragrunt.hcl` inputs) | Value of the `Team` tag |
| `localstack_endpoint` | string | `http://localstack:4566` | Endpoint used for every AWS service |
| `region` | string | `us-east-1` | AWS region of the provider |

## Outputs

| Name | Description |
|------|-------------|
| `logs_bucket` | Name of the logs bucket |

## Topology

```mermaid
flowchart LR
    TG["terragrunt.hcl (inputs: team)"]
    P["AWS provider (dummy keys)"]
    LS["LocalStack at http://localstack:4566"]
    B["S3 bucket (prefix-logs)"]
    TG -->|"runs module"| P
    P -->|"endpoint localstack_endpoint"| LS
    LS --> B
    B -->|"output logs_bucket"| O["logs_bucket"]
```

## Deploy on LocalStack with kiboUp Cloudstack AI

The local demo serves this directory from `git://git-examples/sld-examples.git`
(branch `main`) with `project_path = terragrunt-s3`.

1. Create a stack in kiboUp Cloudstack AI with the Terragrunt engine pointing at that repository,
   branch `main`, project path `terragrunt-s3`.
2. Create a deployment with the required variable `bucket_prefix` (and optionally
   `team`).
3. Run plan, review it, then apply.

The engine reaches LocalStack through `localstack_endpoint`.
