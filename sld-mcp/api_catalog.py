# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Read-only /api/v2 endpoints `platform_get` may forward, relative to the caller's own
workspace (`/api/v2/workspaces/{ws}` is added by MCP, never named by the model).

Keep equal to READS in sld-api-backend/src/assistant/infrastructure/delegated_v2.py:
the API refuses any other route of a delegated call (403) and still checks the user's
own permissions and scope on these, environment bindings included."""

import re

API_GET_CATALOG: list[tuple[str, str]] = [
    ("/deployments", "Deployments you can see (?project=, ?environment=, ?cloud=)"),
    ("/deployments/{deployment_id}", "One deployment"),
    ("/deployments/{deployment_id}/outputs", "A deployment's outputs, sensitive ones masked"),
    ("/deployments/{deployment_id}/variables", "A deployment's variables, secrets masked"),
    ("/deployments/{deployment_id}/state", "Resources and outputs of its state, no attributes"),
    ("/deployment-regions", "Deployments counted by cloud region"),
    ("/tasks", "Tasks you can see, newest first (?deployment_id=)"),
    ("/tasks/{task_id}", "A task and its state"),
    ("/scans", "Security scans, newest first"),
    (
        "/scans/{scan_id}",
        "One scan and its findings; for a large one query severity=critical,high and brief=true",
    ),
    ("/stacks", "Stacks you can see"),
    ("/stacks/{stack_id}", "One stack"),
    ("/stacks/{stack_id}/variables", "Variables a stack declares, sensitive defaults masked"),
    ("/module-catalog", "Official Terraform modules to compose a stack from"),
    ("/module-catalog/module", "Inputs and outputs of a module (?source=, ?version=)"),
    ("/module-catalog/repository", "Terraform modules of a repository (?repo_url=, ?ref=)"),
    ("/workflows", "Workflows you can see"),
    ("/workflows/{workflow_id}", "One workflow"),
    ("/workflow-runs", "Workflow runs, newest first"),
    ("/workflow-runs/{workflow_run_id}", "A run and its steps"),
    ("/activity", "Who did what, newest first"),
    ("/finops-summary", "Budget against estimated monthly spend, per project"),
    ("/budgets", "Budgets you can see"),
    ("/schedules", "Schedules"),
    ("/cloud-accounts", "Cloud accounts (no secrets)"),
    ("/integrations", "Integrations (no secrets)"),
    ("/projects", "Projects you reach"),
    ("/environments", "Environments you reach"),
    ("/dashboards", "Dashboards you can see"),
    ("/dashboards/{dashboard_id}", "A dashboard and its charts"),
    ("/governance/templates", "Governance rule templates (security and cost, per cloud)"),
    ("/governance/policies", "Governance rules: what they check, detect or enforce"),
    ("/governance/policies/{governance_policy_id}", "One governance rule"),
    (
        "/governance/policies/{governance_policy_id}/runs",
        "A rule's runs: resources matched and acted on",
    ),
    ("/cost-recommendations", "Savings recommendations"),
    ("/schedules/{schedule_id}/runs", "A schedule's runs"),
    ("/clusters", "Kubernetes clusters you can see"),
    ("/clusters/{cluster_id}", "One cluster"),
    ("/clusters/{cluster_id}/info", "A cluster's version and nodes, live"),
    ("/clusters/{cluster_id}/usage", "A cluster's CPU and memory use, live"),
    (
        "/clusters/{cluster_id}/resources/{kind}",
        "Live resources of one kind (secrets: key names only)",
    ),
    ("/clusters/{cluster_id}/helm-releases", "Helm releases in a cluster, live"),
    ("/clusters/{cluster_id}/addons", "Add-ons installed in a cluster"),
    ("/cloud-inventory", "Resource kinds each cloud can list"),
    (
        "/cloud-inventory/{provider}/{binding_id}/{resource}",
        "Live resources of one kind in a cloud account, read-only (binding_id from"
        " /cloud-accounts; slow: up to 90 s)",
    ),
]
# Each template as an anchored regex (one path segment per {x}).
API_GET_PATTERNS = [
    re.compile("^" + re.sub(r"\{[^}]+\}", r"[^/]+", tmpl) + "$") for tmpl, _ in API_GET_CATALOG
]


def allowed(path: str) -> bool:
    return any(p.match(path) for p in API_GET_PATTERNS)
