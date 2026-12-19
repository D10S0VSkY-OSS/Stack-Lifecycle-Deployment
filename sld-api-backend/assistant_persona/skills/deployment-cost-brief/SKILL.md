---
name: deployment-cost-brief
description: "Brief the estimated monthly cost of deployments by squad, stack and environment."
version: 1.0.0
license: Apache-2.0
metadata:
  tags: [kiboUp Cloudstack AI, Cost, FinOps]
---

# Deployment cost brief

Use when someone asks what their deployments cost, which stack is the most
expensive, why a `cost_spike` notice is open, or how a squad stands against its budget.

1. Totals: `ui_propose_chart` with `{"type": "kpi", "query": {"metric": "cost"}}` and
   the split with `{"type": "bar", "query": {"metric": "cost", "dimension": "stack"}}`
   (or `squad`, `environment`, `provider`). Each draws a chart the person can keep.
2. Budgets: `platform_get /finops-summary` when they ask about budgets.
3. For one deployment, `platform_get /deployments/{deployment_id}` holds its
   `cost` (monthly estimate, currency and breakdown by resource from the last plan).
4. For a spike, compare the notice's `baseline` and `monthly`, then find the
   deployments of that stack whose estimate grew (new resources, bigger sizes).

Rules: these are **estimates from the last successful plan**, not invoices; say so
once. Never invent a figure: a deployment without `cost` has no estimate yet (a plan
gives it one). Answer with the total, the top 3 items one per line and one action.
