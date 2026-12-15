# Azure

Container Apps for every service, with PostgreSQL Flexible Server and Blob Storage. There are no machines to look after.

> These files pass `terraform validate`. They have not been applied to a live account by the project yet: try them in a test account first, and [open an issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) with what you find.

| Part | Where it runs |
| --- | --- |
| web | Container App, open to the internet |
| api, worker, schedule, remote-state, mcp, scanner, opa | Container Apps, reachable only inside the environment |
| Database | PostgreSQL Flexible Server 16 in its own subnet |
| Queue and cache | Redis in a Container App |
| Terraform states | Blob container with versions |
| Secrets | Container Apps secrets |

Azure's managed Redis always asks for a password and TLS, which the platform does not support yet. Redis runs as one more container instead: if it restarts, the jobs that were waiting in the queue have to be started again.

## Install

You need a subscription, the `az` CLI and Terraform 1.5 or later.

```sh
az login
az provider register --namespace Microsoft.App
cd deploy/terraform/azure
cat > terraform.tfvars <<'VARS'
subscription_id = "00000000-0000-0000-0000-000000000000"
location        = "westeurope"
edition         = "light"        # or "pro"
VARS
terraform init
terraform apply
terraform output url
```

`terraform.tfstate` holds the generated secrets, the vault key included. Keep it in a private, encrypted [backend](https://developer.hashicorp.com/terraform/language/backend), and back it up.

## Create the administrator

```sh
az containerapp exec --resource-group cloudstack --name cloudstack-api \
  --command "python first_admin.py"
```

## Your own domain

Set `public_url = "https://cloudstack.example.com"`, apply, and add the custom domain to the `cloudstack-web` app.

## Good to know

- **Deploying a new version can cut a long job.** A container has ten minutes to stop. Change the worker when nothing is running.
- **Jobs run next to the vault key**, inside the worker. See [security](security.md).
- **Cost**: the database and one replica of each app are always on.
- To delete everything, set `deletion_protection = false`, apply, and run `terraform destroy`. The vault key is protected too: remove its `prevent_destroy` first.
