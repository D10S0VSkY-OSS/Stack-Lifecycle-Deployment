# cdk-sqs

AWS CDK (Python) app that creates one SQS queue and one S3 bucket inside a single
stack, `SldCdkSqs`, and tags the whole stack with `ManagedBy=sld`. It is deployed
by kiboUp Cloudstack AI's `cdk` engine. Region, keys and endpoint come from the deployment's cloud
account (LocalStack in the demo), not from the app.

## Resources

- `aws_cdk.aws_sqs.Queue` logical id `Queue`: name from context `queue_name`,
  retention 4 days, removal policy `DESTROY`.
- `aws_cdk.aws_s3.Bucket` logical id `Bucket`: name from context `bucket_name`,
  versioning enabled, removal policy `DESTROY` (works on an empty bucket only).
- Stack-wide tag `ManagedBy=sld`.

## Inputs

Inputs are CDK context values (`cdk.json` holds the defaults; deployment variables
override them).

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `queue_name` | string | `sld-cdk-queue` | Name of the SQS queue |
| `bucket_name` | string | `sld-cdk-bucket` | Name of the S3 bucket |

Python dependencies (`requirements.txt`): `aws-cdk-lib==2.278.0`, `constructs==10.8.1`.

## Outputs

| Name | Description |
|------|-------------|
| `QueueUrl` | URL of the queue |
| `BucketArn` | ARN of the bucket |

## Topology

```mermaid
flowchart LR
    LS["LocalStack at http://localstack:4566"]
    STACK["CDK stack SldCdkSqs"]
    Q["SQS queue (retention 4 days)"]
    B["S3 bucket (versioned)"]
    STACK -->|"deploys to"| LS
    STACK --> Q
    STACK --> B
    Q -->|"output QueueUrl"| O1["QueueUrl"]
    B -->|"output BucketArn"| O2["BucketArn"]
```

## Deploy on LocalStack with kiboUp Cloudstack AI

The local demo serves this directory from `git://git-examples/sld-examples.git`
(branch `main`) with `project_path = cdk-sqs`.

1. Create a stack in kiboUp Cloudstack AI with the `cdk` engine, repository
   `git://git-examples/sld-examples.git`, branch `main`, project path `cdk-sqs`.
2. Create a deployment on a LocalStack cloud account and set `queue_name` and
   `bucket_name` (optional: the `cdk.json` defaults apply otherwise).
3. Run plan, review it, then apply.

The app has no endpoint variable: the cloud account of the deployment points the
AWS SDK at LocalStack.
