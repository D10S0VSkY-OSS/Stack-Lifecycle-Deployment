"""A minimal CDK app: one SQS queue and one S3 bucket, deployed by SLD's cdk engine.

Names come from CDK context (the deployment's variables). Region, keys and endpoint
come from the deployment's cloud account (LocalStack in the demo).
"""

import aws_cdk as cdk
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_sqs as sqs


class SqsStack(cdk.Stack):
    def __init__(self, scope: cdk.App, construct_id: str) -> None:
        super().__init__(scope, construct_id)
        queue = sqs.Queue(
            self, "Queue",
            queue_name=self.node.get_context("queue_name"),
            retention_period=cdk.Duration.days(4),
            removal_policy=cdk.RemovalPolicy.DESTROY,
        )  # fmt: skip
        bucket = s3.Bucket(
            self, "Bucket",
            bucket_name=self.node.get_context("bucket_name"),
            versioned=True,
            removal_policy=cdk.RemovalPolicy.DESTROY,  # an empty bucket only
        )  # fmt: skip
        cdk.Tags.of(self).add("ManagedBy", "sld")
        cdk.CfnOutput(self, "QueueUrl", value=queue.queue_url)
        cdk.CfnOutput(self, "BucketArn", value=bucket.bucket_arn)


app = cdk.App()
SqsStack(app, "SldCdkSqs")
app.synth()
