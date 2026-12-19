# ec2-instance

Terraform / OpenTofu stack that creates a single tiny EC2 instance, meant to try
power off / power on from kiboUp Cloudstack AI: it has nothing else, so the power plan lists one
resource. The provider is LocalStack only (dummy keys, checks skipped, only the
`ec2` and `sts` endpoints overridden to `localstack_endpoint`).

## Resources

- `aws_instance.this`: instance type `t3.nano`, AMI `var.ami`, tags `Name`,
  `Environment` and `ManagedBy=sld`.

## Inputs

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `name` | string | `sld-power-test` | Value of the `Name` tag |
| `ami` | string | `ami-df5de72bdb3b` | AMI id (an image LocalStack's EC2 mock ships with) |
| `environment` | string | `dev` | Value of the `Environment` tag |
| `localstack_endpoint` | string | `http://localstack:4566` | Endpoint for EC2 and STS |
| `region` | string | `us-east-1` | AWS region of the provider |

No input is required.

## Outputs

| Name | Description |
|------|-------------|
| `instance_id` | Id of the instance |

## Topology

```mermaid
flowchart LR
    P["AWS provider (dummy keys)"]
    LS["LocalStack at http://localstack:4566"]
    I["EC2 instance (t3.nano)"]
    P -->|"ec2 and sts endpoints"| LS
    LS --> I
    I -->|"output instance_id"| O["instance_id"]
```

## Deploy on LocalStack with kiboUp Cloudstack AI

The local demo serves this directory from `git://git-examples/sld-examples.git`
(branch `main`) with `project_path = ec2-instance`.

1. Create a stack in kiboUp Cloudstack AI (Terraform or OpenTofu engine) pointing at that
   repository, branch `main`, project path `ec2-instance`.
2. Create a deployment; every variable has a default, so none is mandatory.
3. Run plan, review it, then apply. Afterwards the power off / on actions act on
   the one instance.

The engine reaches LocalStack through `localstack_endpoint`.
