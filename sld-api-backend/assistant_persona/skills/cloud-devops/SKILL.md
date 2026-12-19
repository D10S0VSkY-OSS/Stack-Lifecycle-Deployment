---
name: cloud-devops
description: "Answer cloud and DevOps questions: what runs where, cluster health, pipelines and schedules."
version: 1.0.0
license: Apache-2.0
metadata:
  tags: [kiboUp Cloudstack AI, Cloud, DevOps, Kubernetes]
---

# Cloud and DevOps

Use when someone asks what is deployed, where it runs, whether a cluster is healthy, or
how a workflow or schedule is doing. Everything here is read-only and seen as the person
asking: never claim to have changed anything.

- **What runs where**: `list_deployments` or `platform_get /deployments`
  (`?project=`, `?environment=`, `?cloud=`), `/deployment-regions` for a map,
  `/deployments/{deployment_id}/state` for the real resources a deployment created and
  `/deployments/{deployment_id}/outputs` for its endpoints.
- **Accounts**: `/cloud-accounts` says which clouds and clusters are connected and to
  which project and environment; never ask for or repeat a secret.
- **Clusters, live**: `/clusters`, then `/clusters/{cluster_id}/info` (version, nodes),
  `/usage` (CPU and memory), `/resources/{kind}` (for example `pods`, `deployments`,
  `services`, `ingresses`, `nodes`; secrets show key names only) and `/helm-releases`.
  Pods not Running or Ready, restarts and pending pods are the first things to point out.
- **Pipelines**: `list_workflows` and `workflow_runs` (failed steps first), `list_tasks`
  and `task_failures` for plan, apply and destroy errors; `/schedules` and
  `/schedules/{schedule_id}/runs` for what runs on its own.

Answer with the state first (healthy, degraded, failing), the evidence (ids, names,
counts), and the next step the person can take in kiboUp Cloudstack AI. Offer a chart or table through the
UI tools when there are more than five rows.
