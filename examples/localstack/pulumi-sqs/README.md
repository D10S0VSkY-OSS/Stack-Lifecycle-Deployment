# pulumi-sqs

Pulumi YAML program (`runtime: yaml`, no language runtime needed) named
`sld-localstack-sqs` that creates one SQS queue on LocalStack. It is deployed by
kiboUp Cloudstack AI's `pulumi` engine. Pulumi state lives in a LocalStack S3 bucket, set by the
stack's `backend_url` engine option, not by this file.

## Resources

- `localstack` (`pulumi:providers:aws`): region `us-east-1`, access key and secret
  key `test`, credential validation, account id request and metadata checks
  skipped, `sqs` and `sts` endpoints set to `http://localstack:4566`.
- `queue` (`aws:sqs:Queue`): name from config `queueName`, created through the
  `localstack` provider.

## Inputs

Pulumi config.

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `queueName` | string | required | Name of the SQS queue |

The provider endpoint is fixed in the file (`http://localstack:4566`).

## Outputs

| Name | Description |
|------|-------------|
| `queueUrl` | URL of the queue (`${queue.url}`) |

## Topology

```mermaid
flowchart LR
    PR["Pulumi program sld-localstack-sqs"]
    PV["Provider localstack (aws, dummy keys)"]
    LS["LocalStack at http://localstack:4566"]
    Q["SQS queue"]
    PR --> PV
    PV -->|"sqs and sts endpoints"| LS
    Q -->|"option provider"| PV
    LS --> Q
    Q -->|"output queueUrl"| O["queueUrl"]
```

## Deploy on LocalStack with kiboUp Cloudstack AI

The local demo serves this directory from `git://git-examples/sld-examples.git`
(branch `main`) with `project_path = pulumi-sqs`.

1. Create a stack in kiboUp Cloudstack AI with the `pulumi` engine pointing at that repository,
   branch `main`, project path `pulumi-sqs`, with the `backend_url` engine option
   set to a LocalStack S3 bucket.
2. Create a deployment with the required config `queueName`.
3. Run plan (preview), review it, then apply (up).

The endpoint is hard-coded in the provider resource, so LocalStack must be
reachable at `http://localstack:4566`.
