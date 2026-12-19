---
name: failed-deploy-triage
description: "Find why a deployment's plan, apply or destroy failed and the smallest fix."
version: 1.0.0
license: Apache-2.0
metadata:
  tags: [kiboUp Cloudstack AI, Deployments, Troubleshooting]
---

# Failed deployment triage

Use when someone asks why a deployment failed, or a `failed_deployment` notice is open.

1. Find the deployment: `list_deployments` (filter by environment) or
   `platform_get /deployments/{deployment_id}` when the id is known.
2. `task_failures` for the latest failed tasks you can see, or
   `platform_get /tasks` (with `query={"deployment_id": <id>}`) and then
   `/tasks/{task_id}` for the failed task's log.
3. Read the error tail and classify it, one of: credentials or permissions (cloud
   account), state lock or backend, provider or module version, invalid variable,
   quota or limit, resource conflict (already exists, dependency), timeout.
4. Check the inputs behind that class: `/deployments/{deployment_id}/variables`,
   the stack (`/stacks/{stack_id}`: branch, IaC engine and version), and for
   credentials only whether an account exists for the project and environment
   (`/cloud-accounts`, never its secrets).
5. If the last run is older than a later success, say it already recovered.

Answer: one sentence with the cause and the failing resource or line, the evidence
(task id, the 1-3 error lines that matter), the smallest fix the person can make in
kiboUp Cloudstack AI (variable, branch, account, version) and whether a new plan is the next step.
Never say you re-ran or fixed anything.
