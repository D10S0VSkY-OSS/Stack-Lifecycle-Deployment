# Google Cloud

Cloud Run for every service, with Cloud SQL, Memorystore and a bucket. There are no machines to look after.

> These files pass `terraform validate`. They have not been applied to a live account by the project yet: try them in a test account first, and [open an issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) with what you find.

| Part | Where it runs |
| --- | --- |
| web | Cloud Run service, open to the internet |
| api, remote-state, mcp, opa | Cloud Run services, reachable only from your network |
| worker, schedule, scanner | Cloud Run worker pools: always on, with no address |
| Database | Cloud SQL for PostgreSQL 16, private address, daily backups |
| Queue and cache | Memorystore for Redis, private address |
| Terraform states | Cloud Storage bucket with versions |
| Secrets | Secret Manager |

The portal is a Next.js server that keeps the session and calls the API, so it runs on Cloud Run too and not on a static host. The workers read a queue and answer no requests, which is what worker pools are for.

## Install

You need a project with billing, the `gcloud` CLI and Terraform 1.5 or later.

```sh
gcloud auth application-default login
cd deploy/terraform/gcp
cat > terraform.tfvars <<'VARS'
project_id = "my-project"
region     = "europe-west1"
edition    = "light"        # or "pro"
VARS
terraform init
terraform apply
terraform output url
```

`terraform.tfstate` holds the generated secrets, the vault key included. Keep it in a private, encrypted [backend](https://developer.hashicorp.com/terraform/language/backend), and back it up.

## Create the administrator

The API is not on the internet. Open a shell in its container:

```sh
gcloud beta run services ssh cloudstack-api --region europe-west1
python first_admin.py
```

## Your own domain

Set `public_url = "https://cloudstack.example.com"`, apply, and map the domain to the `cloudstack-web` service with a load balancer or a Cloud Run domain mapping.

## Good to know

- **Deploying a new version can cut a job.** Cloud Run gives a container 10 seconds to stop. Change the worker when nothing is running.
- **Jobs run next to the vault key**, inside the worker. See [security](security.md).
- **Cost**: the database, Redis, the NAT gateway and one instance of each service are always on.
- To delete everything, set `deletion_protection = false`, apply, empty the bucket and run `terraform destroy`. The vault key is protected too: remove its `prevent_destroy` first.
