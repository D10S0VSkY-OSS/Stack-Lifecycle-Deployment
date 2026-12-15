# AWS

ECS on Fargate for every service, with RDS, ElastiCache and S3. There are no machines to look after.

> These files pass `terraform validate`. They have not been applied to a live account by the project yet: try them in a test account first, and [open an issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) with what you find.

| Part | Where it runs |
| --- | --- |
| web | ECS service behind an Application Load Balancer with your certificate |
| api, worker, schedule, remote-state, mcp, scanner, opa | ECS services in private subnets, joined by Service Connect |
| Database | RDS for PostgreSQL 16, encrypted, seven days of backups |
| Queue and cache | ElastiCache for Redis |
| Terraform states | S3 bucket with versions |
| Secrets | Secrets Manager |

Only remote-state can read the bucket of states. A deployment uses the account that its project has in **Providers**, never an identity of the platform.

## Install

You need Terraform 1.5 or later, credentials for the account and a certificate in ACM for the address of the portal, in the same region.

```sh
cd deploy/terraform/aws
cat > terraform.tfvars <<'VARS'
region          = "eu-west-1"
public_url      = "https://cloudstack.example.com"
certificate_arn = "arn:aws:acm:eu-west-1:111122223333:certificate/..."
edition         = "light"        # or "pro"
VARS
terraform init
terraform apply
terraform output load_balancer
```

Point the DNS of your address at the `load_balancer` output.

`terraform.tfstate` holds the generated secrets, the vault key included. Keep it in a private, encrypted [backend](https://developer.hashicorp.com/terraform/language/backend), and back it up.

## Create the administrator

You need the [Session Manager plugin](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html) of the AWS CLI.

```sh
task=$(aws ecs list-tasks --cluster cloudstack --service-name api --query 'taskArns[0]' --output text)
aws ecs execute-command --cluster cloudstack --task "$task" --container api \
  --interactive --command "python first_admin.py"
```

## Good to know

- **Deploying a new version can cut a job.** Fargate gives a container two minutes to stop. Change the worker when nothing is running.
- **Jobs run next to the vault key**, inside the worker. See [security](security.md).
- **Cost**: the load balancer, the NAT gateway, the database, Redis and one task per service are always on.
- To delete everything, set `deletion_protection = false`, apply, empty the bucket and run `terraform destroy`. The vault key is protected too: remove its `prevent_destroy` first.
