# sqs-queue

Terraform / OpenTofu stack that creates an SQS queue plus a dead-letter queue and
wires them with a redrive policy. The provider is LocalStack only: dummy keys
(`test`), path-style S3, checks skipped, and the endpoints for dynamodb, iam,
lambda, logs, s3, sqs and sts overridden to `localstack_endpoint`.

## Resources

- `aws_sqs_queue.dead_letter`: name `<queue_name>-dlq`.
- `aws_sqs_queue.this`: name `var.queue_name`, retention `var.retention_seconds`,
  redrive policy sending messages to the dead-letter queue after
  `maxReceiveCount = 5`.

## Inputs

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `queue_name` | string | required | Name of the main queue (also prefixes the DLQ name) |
| `retention_seconds` | number | `345600` | Message retention of the main queue, in seconds |
| `localstack_endpoint` | string | `http://localstack:4566` | Endpoint used for every AWS service |
| `region` | string | `us-east-1` | AWS region of the provider |

## Outputs

| Name | Description |
|------|-------------|
| `queue_url` | URL of the main queue |

## Topology

```mermaid
flowchart LR
    P["AWS provider (dummy keys)"]
    LS["LocalStack at http://localstack:4566"]
    Q["SQS queue"]
    D["SQS dead-letter queue (-dlq)"]
    P -->|"endpoint localstack_endpoint"| LS
    LS --> Q
    LS --> D
    Q -->|"redrive after 5 receives"| D
    Q -->|"output queue_url"| O["queue_url"]
```

## Deploy on LocalStack with kiboUp Cloudstack AI

The local demo serves this directory from `git://git-examples/sld-examples.git`
(branch `main`) with `project_path = sqs-queue`.

1. Create a stack in kiboUp Cloudstack AI (Terraform or OpenTofu engine) pointing at that
   repository, branch `main`, project path `sqs-queue`.
2. Create a deployment with the required variable `queue_name`.
3. Run plan, review it, then apply.

The engine reaches LocalStack through `localstack_endpoint`.
