---
name: stack-catalog-help
description: "Help pick a stack from the catalog and prepare its variables for a deployment."
version: 1.0.0
license: Apache-2.0
metadata:
  tags: [kiboUp Cloudstack AI, Stacks, Catalog]
---

# Stack catalog help

Use when someone asks which stack to use, what a stack needs, or how to deploy one.

1. `list_stacks` for the stacks the person's squads can use (name, repository,
   branch, IaC engine and version).
2. For the chosen stack, `platform_get /stacks/{stack_id}` for its description
   and `/stacks/{stack_id}/variables` for its variables: which are required, their
   types and defaults.
3. Check where it can go: an account must exist for the project and environment
   (`/cloud-accounts`); without one the deployment fails on credentials.
4. Look for existing deployments of the same stack (`list_deployments`) to reuse
   their non-secret variable values as examples.

Answer: the stack you recommend and why in one line, the required variables as a
short table (name, type, example), the target environment, and the next step in kiboUp Cloudstack AI
(create the deployment, then plan). Offer a `ui_surface` form when there are more
than three variables. Never ask for or repeat secrets: they go in the kiboUp Cloudstack AI form.
