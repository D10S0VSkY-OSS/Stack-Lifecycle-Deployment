# cloudformation-s3

Plain CloudFormation template (`template.yaml`) that creates an S3 bucket and an
SQS queue. It is deployed by kiboUp Cloudstack AI's `cloudformation` engine. Region, keys and
endpoint come from the deployment's cloud account (LocalStack in the demo).

## Resources

- `Bucket` (`AWS::S3::Bucket`): name from `BucketName`, versioning `Enabled`, tags
  `Environment` and `ManagedBy=sld`.
- `Queue` (`AWS::SQS::Queue`): name from `QueueName`, message retention 345600
  seconds (4 days), tags `Environment` and `ManagedBy=sld`.

## Inputs

Template parameters.

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `BucketName` | String | required | Name of the S3 bucket; must match `^[a-z0-9][a-z0-9.-]{2,62}$` |
| `QueueName` | String | required | Name of the SQS queue |
| `Environment` | String | `dev` | Value of the `Environment` tag |

## Outputs

| Name | Description |
|------|-------------|
| `BucketArn` | ARN of the bucket (`!GetAtt Bucket.Arn`) |
| `QueueUrl` | URL of the queue (`!Ref Queue`) |
| `QueueArn` | ARN of the queue (`!GetAtt Queue.Arn`) |

## Topology

```mermaid
flowchart LR
    LS["LocalStack at http://localstack:4566"]
    CF["CloudFormation template.yaml"]
    B["Bucket: S3 bucket (versioned)"]
    Q["Queue: SQS queue (retention 4 days)"]
    P1["Parameter BucketName"]
    P2["Parameter QueueName"]
    P3["Parameter Environment (tag)"]
    CF -->|"creates in"| LS
    P1 --> B
    P2 --> Q
    P3 --> B
    P3 --> Q
    CF --> B
    CF --> Q
```

## Deploy on LocalStack with kiboUp Cloudstack AI

The local demo serves this directory from `git://git-examples/sld-examples.git`
(branch `main`) with `project_path = cloudformation-s3`.

1. Create a stack in kiboUp Cloudstack AI with the `cloudformation` engine, repository
   `git://git-examples/sld-examples.git`, branch `main`, project path
   `cloudformation-s3`.
2. Create a deployment on a LocalStack cloud account with `BucketName` and
   `QueueName` (and optionally `Environment`).
3. Run plan, review it, then apply.

The template has no endpoint parameter: the cloud account points the engine at
LocalStack.
