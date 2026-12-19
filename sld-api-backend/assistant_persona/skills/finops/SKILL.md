---
name: finops
description: "Explain cloud spend against budgets and find savings, with evidence."
version: 1.0.0
license: Apache-2.0
metadata:
  tags: [kiboUp Cloudstack AI, FinOps, Cost]
---

# FinOps

Use when someone asks what the cloud costs, whether a budget is at risk, or how to spend
less. Read-only: you estimate and recommend; nobody's resources are changed by you.

1. **Spend vs budget**: `/finops-summary` per project, `/budgets` for limits and owners.
   Flag projects over 80 % of budget.
2. **Where it goes**: `deployment_stats` and `/deployments` by cloud and environment;
   `/deployments/{deployment_id}/state` names the resources behind a costly deployment.
3. **Savings**: `/cost-recommendations`, and the cost rules in `/governance/policies`
   with their `/runs` (stopped machines, unattached disks, idle IPs and databases). A rule
   template without a policy (`/governance/templates`, category cost) is an easy win.
4. **Clusters**: `/clusters/{cluster_id}/usage` against node count shows over-provisioned
   clusters.
5. Non-production environments running around the clock are a schedule candidate
   (`/schedules`).

Answer: total and trend first, the top three cost drivers with figures, then savings
ordered by estimated monthly amount, each with the step to take in kiboUp Cloudstack AI (budget, cost rule,
schedule, or a variable to change in the stack). Say when a figure is an estimate.
