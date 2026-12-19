# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Tenant columns and where the legacy squads live."""

from sqlalchemy import Column, ForeignKey, Uuid
from sqlalchemy.orm import deferred

# Cloud accounts: one workspace each since P3 (step p3_05); squad and environment strings.
PROVIDER_TABLES = ("aws_provider", "azure_provider", "gcloud_provider", "custom_provider")

# Tables whose rows belong to one workspace; tenancy_bootstrap adds the column to each.
TENANT_TABLES = (
    "api_keys",
    "stacks",
    "stack_monorepos",
    "deployments",
    "tasks",
    "activity_logs",
    "integrations",
    "workflows",
    "workflow_runs",
    "workflow_run_nodes",
    "scan_results",
    "policies",
    "policy_runs",
    "budgets",
    "schedules",
    "schedule_runs",
    "dashboards",
    "dashboard_charts",
    "assistant_conversations",
    "assistant_notices",
    "assistant_notice_states",
    "assistant_looks",
    "assistant_cost_baselines",
    "projects",
    "environments",
    "stack_forms",
    *PROVIDER_TABLES,
    "cloud_accounts",
    "cloud_account_bindings",
    "opa_policies",
    "power_states",
    "webhooks",
    "webhook_deliveries",
    "task_watches",
    "webhook_triggers",
    "webhook_calls",
)

# Tenant tables with a plain `squad` string: each gets project_id, filled from it.
PROJECT_TABLES = (
    "deployments",
    "tasks",
    "schedules",
    "policies",
    "scan_results",
    "workflows",
    "workflow_runs",
    "budgets",
    "dashboards",
    "assistant_notices",
    "assistant_cost_baselines",
)

# Tenant tables with an `environment` string: each gets environment_id, filled from it.
ENVIRONMENT_TABLES = ("deployments", "scan_results")

# Squads stored as JSON lists: (table, column). Sources of projects only.
JSON_SQUAD_COLUMNS = (
    ("users", "squad"),
    ("stacks", "squad_access"),
    ("activity_logs", "squad"),
    ("integrations", "squad"),
)


def tenancy_only(column: Column):
    """Deferred: v1 serialises some ORM rows whole, and its payloads must not change."""
    return deferred(column)


def workspace_column():
    """Owning workspace: required, backfilled to the default workspace on old installs."""
    return tenancy_only(Column(Uuid, ForeignKey("workspaces.id"), nullable=False, index=True))


def project_column():
    """Project of the row; NULL for squad "*" (workspace-wide)."""
    return tenancy_only(Column(Uuid, ForeignKey("projects.id"), nullable=True, index=True))


def environment_column():
    return tenancy_only(Column(Uuid, ForeignKey("environments.id"), nullable=True, index=True))
