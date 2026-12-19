# Configuration

Everything is an environment variable. The installers set what is needed; the rest is optional.

## Where to set it

| Install | API and scheduler | Worker |
| --- | --- | --- |
| Docker Compose | `environment` of `api` and `schedule` in `compose.override.yaml` | `environment` of `worker` |
| Kubernetes | `api.extraEnv`, or `api.extraEnvFrom` for a Secret | `worker.extraEnv` |
| Terraform | `api_env` | Edit `deploy/terraform/platform` |

## Secrets

| Variable | Used by | What it protects |
| --- | --- | --- |
| `SLD_SECRET_VAULT` | api, schedule, worker, scanner | Cloud credentials and personal model connections. **Never change it.** |
| `SLD_SECRET_KEY` | api, schedule, worker | Sessions. A new value signs everyone out. |
| `SLD_REMOTE_STATE_TOKEN` | api, schedule, remote-state | The API's access to the states |
| `SLD_STATE_TOKEN_KEY` | api, schedule, remote-state | The token each job gets, valid for its own state only |
| `SLD_MCP_DELEGATION_KEY` | api, schedule, mcp | Proof of who the assistant is reading for |

The platform does not start with a missing, short or well-known secret.

## Reach private servers

The platform refuses to connect to private addresses, so that nobody can use it to look around your network. List the ones you want:

| Variable | Example | Opens |
| --- | --- | --- |
| `SLD_KUBE_API_ALLOWLIST` | `10.0.0.5:6443` | Kubernetes API servers |
| `SLD_SSH_HOST_ALLOWLIST` | `10.0.1.20` | SSH servers |
| `SLD_VSPHERE_HOST_ALLOWLIST` | `vcenter.corp.local` | vCenters |
| `SLD_GIT_TRUSTED_HOSTS` | `git.corp.local` | Git servers over `git://` |

Set the same list in the API and in the worker.

## Where Terraform states are kept

`SLD_STORAGE_BACKEND` in remote-state:

| Value | Also set |
| --- | --- |
| `local` | Nothing: a volume in `/data` |
| `s3` | `SLD_BUCKET`, `AWS_DEFAULT_REGION` and a role or keys |
| `gcp` | `SLD_BUCKET` and a service account |
| `azure` | `SLD_CONTAINER`, `AZURE_STORAGE_CONNECTION_STRING` |
| `mongodb` | `MONGODB_URL`, `MONGODB_USER`, `MONGODB_PASSWD`: for installs that already use it |

Changing the backend does not move the states. Copy them first, or the next plan will want to create everything again.

## Plan costs

By default a plan's cost comes from a small built-in table. For real list prices of AWS, Azure and Google Cloud, set these in the API or in Settings:

| Variable | Value |
| --- | --- |
| `SLD_COST_ESTIMATOR` | `price-api` |
| `SLD_PRICE_API_URL` | The address of a price API compatible with Infracost: `https://…`, or a service name on an internal network |
| `SLD_PRICE_API_KEY` | Its key |

The worker reads the plan itself and asks only for prices, so the plan stays on your servers. If the price API fails, the built-in table is used. Terraform, OpenTofu and Terragrunt plans are supported; with `SLD_JOB_RUNNER=container` the built-in table is used.

## Limits

| Variable | Default | What it is |
| --- | --- | --- |
| `SLD_DEPLOY_TMOUT` | `7200` | Seconds a job may take |
| `SLD_GIT_TMOUT` | `60` | Seconds to clone a repository |
| `SLD_MCP_TOKEN_DAYS` | `90` | Life of a personal MCP token |
