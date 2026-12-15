# Editions

Both editions are the same open source code and the same images. Light runs fewer services; Pro adds security scans, policies and a durable queue.

| | Light | Pro |
| --- | --- | --- |
| Deployments, workflows, schedules, drift | Yes | Yes |
| Workspaces, roles, single sign-on | Yes | Yes |
| Budgets and cost estimates | Yes | Yes |
| Assistant, API and MCP | Yes | Yes |
| Kubernetes clusters | Yes | Yes |
| Cloud account posture scans (Prowler) | No | Yes |
| IaC scans (Checkov, Trivy) | No | Yes |
| Scheduled governance policies (Cloud Custodian) | No | Yes |
| OPA policies that can stop a deployment | No | Yes |
| Queue | Redis | RabbitMQ (Redis in the managed clouds) |
| Services | 8 | 11 |
| Memory at rest | About 1 GB | About 1.2 GB |

A plan or an apply needs more memory while it runs: allow 4 GB for light and 8 GB for Pro.

## What runs

| Service | Image | Light | Pro | What it does |
| --- | --- | --- | --- | --- |
| web | `sld-web` | Yes | Yes | The portal. The only service people reach. |
| api | `sld-api` | Yes | Yes | Rules, permissions and data. Migrates the database when it starts. |
| schedule | `sld-api` | Yes | Yes | Starts what is due. |
| worker | `sld-worker` | Yes | Yes | Runs Terraform and the other engines. |
| remote-state | `sld-remote-state` | Yes | Yes | Terraform states, with locks and history. |
| mcp | `sld-mcp` | Yes | Yes | Read-only tools for the assistant and your own agents. |
| postgres | `postgres` | Yes | Yes | The database. |
| redis | `redis` | Yes | Yes | Locks, live logs and, in light, the queue. |
| scanner | `sld-prowler-worker` | No | Yes | Scans and governance policies. |
| opa | `openpolicyagent/opa` | No | Yes | Evaluates your policies. |
| rabbitmq | `rabbitmq` | No | Yes | The queue, kept on disk. |

## Asking light for a scan

The API answers `503` with the code `SCAN_WORKER_DISABLED`. Nothing waits in a queue that no one reads.

## Change edition

Data stays where it is in both directions. Let the running jobs finish first, because the two editions use different queues.

- **Docker Compose**: set `COMPOSE_FILE=compose.yaml:compose.pro.yaml` in `.env` and run `docker compose up -d`. To go back, set it to `compose.yaml` and add `--remove-orphans`.
- **Kubernetes**: `helm upgrade` with or without `-f values-pro.yaml`.
- **Google Cloud, AWS, Azure**: change `edition` and apply.
