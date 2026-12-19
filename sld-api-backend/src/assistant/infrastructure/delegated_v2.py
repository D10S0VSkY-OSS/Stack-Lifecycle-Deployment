# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""sld-mcp calling /api/v2 on a user's behalf: the same two credentials as v1
(delegated_caller.py), read before any route by the fail-closed guard.

The pair becomes the delegated user pinned to the credential's workspace, like a
workspace API key with its user's own rights: another workspace answers 404 and
every route keeps its permission check. Only the reads listed here are reached; any
other route, writes included, answers 403. Either credential alone is 401.
"""

from starlette.datastructures import Headers

from src.assistant.infrastructure.delegated_caller import (
    DELEGATED_PREFIXES,
    DELEGATION_HEADER,
    _holder,
    _matches,
)
from src.assistant.infrastructure.delegation import delegation_key, read
from src.identity.domain.principal import Principal
from src.identity.infrastructure.http.guard import PublicSurface
from src.users.infrastructure import repositories as users

_WS = "/workspaces/{ws}"
READS = (
    "/deployments",
    "/deployments/{deployment_id}",
    "/deployments/{deployment_id}/outputs",
    "/deployments/{deployment_id}/variables",
    "/deployments/{deployment_id}/state",
    "/deployment-regions",
    "/tasks",
    "/tasks/{task_id}",
    "/scans",
    "/scans/{scan_id}",
    "/stacks",
    "/stacks/{stack_id}",
    "/stacks/{stack_id}/variables",
    "/module-catalog",
    "/module-catalog/module",
    "/module-catalog/repository",
    "/workflows",
    "/workflows/{workflow_id}",
    "/workflow-runs",
    "/workflow-runs/{workflow_run_id}",
    "/activity",
    "/finops-summary",
    "/budgets",
    "/schedules",
    "/cloud-accounts",
    "/integrations",
    "/projects",
    "/environments",
    "/dashboards",
    "/dashboards/{dashboard_id}",
    "/governance/templates",
    "/governance/policies",
    "/governance/policies/{governance_policy_id}",
    "/governance/policies/{governance_policy_id}/runs",
    "/cost-recommendations",
    "/schedules/{schedule_id}/runs",
    "/clusters",
    "/clusters/{cluster_id}",
    "/clusters/{cluster_id}/info",
    "/clusters/{cluster_id}/usage",
    "/clusters/{cluster_id}/resources/{kind}",
    "/clusters/{cluster_id}/helm-releases",
    "/clusters/{cluster_id}/addons",
    "/cloud-inventory",
    "/cloud-inventory/{provider}/{binding_id}/{resource}",
)
DELEGATED_V2 = PublicSurface.declare(
    {("GET", f"{_WS}{path}"): "the assistant reads as the asking user" for path in READS}
    | {("POST", f"{_WS}/dashboards/chart-data"): "computes a chart's rows, writes nothing"}
    | {("POST", f"{_WS}/stack-compositions/previews"): "checks a composition, writes nothing"}
)
"""(method, route template) a delegated call may reach in /api/v2."""


class DelegatedReads:
    """What FailClosedGuard asks about a delegated bearer (its DelegatedSurface)."""

    def handles(self, token: str) -> bool:
        return token.startswith(DELEGATED_PREFIXES)

    def allows(self, method: str, path: str) -> bool:
        return method.upper() != "OPTIONS" and DELEGATED_V2.allows(method, path)

    def resolve(self, db, token: str, headers: Headers) -> Principal | None:
        claims = read(delegation_key(), headers.get(DELEGATION_HEADER, ""))
        holder = _holder(db, token)
        if claims is None or holder is None or not _matches(holder, claims):
            return None
        user = users.get_user_by_id(db, id=int(claims["u"]))
        if user is None or not user.is_active:
            return None
        return Principal(
            user.id,
            user.username,
            user.email,
            via_api_key=True,
            api_key_workspace_id=holder[0],
            locale=getattr(user, "locale", None),
        )
