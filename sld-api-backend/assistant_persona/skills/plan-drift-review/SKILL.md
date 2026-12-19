---
name: plan-drift-review
description: "Review a deployment's plan or drift: what changes, what is destroyed and the risk."
version: 1.0.0
license: Apache-2.0
metadata:
  tags: [kiboUp Cloudstack AI, Plan, Drift]
---

# Plan and drift review

Use when someone asks what a plan will do, whether it is safe to apply, or why a
`drift_detected` notice is open.

1. `platform_get /tasks` (with `query={"deployment_id": <id>}`) and then
   `/tasks/{task_id}` for the last plan's output, and `/deployments/{deployment_id}`
   for its environment, protection and approval.
2. Count resources to add, change, replace and destroy. List every destroy and every
   replace by address: they are the risk.
3. Flag high-risk changes: databases, storage buckets, networks (VPC, subnets,
   gateways), IAM and security groups, DNS, anything in a `prod` environment.
4. For drift, compare `/deployments/{deployment_id}/state` (the recorded state)
   with the plan: changes made outside kiboUp Cloudstack AI show up as updates back to the code.
   Say whether applying would overwrite a manual change.
5. If the deployment is protected or needs approval, say who must act in kiboUp Cloudstack AI.

Answer: the verdict first (safe to apply / review first / do not apply), then the
counts, the destroys and replaces one per line, and one next step (approve, fix the
code, or import the manual change). You cannot plan, apply or approve.
