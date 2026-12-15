# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/cost-recommendations of /api/v2."""

from typing import Annotated

from fastapi import APIRouter

from src.cloud_accounts.infrastructure.sql_accounts import SqlCloudAccounts
from src.cost_recommendations.application.dto import AccountAdviceOut, RecommendationsOut
from src.cost_recommendations.application.recommend import recommend, usable_accounts
from src.cost_recommendations.infrastructure.aws_advisor import aws_recommendations
from src.cost_recommendations.infrastructure.aws_opener import open_aws
from src.cost_recommendations.infrastructure.gcp_advisor import gcp_recommendations, open_gcp
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Cost recommendations"],
    responses=error_responses(401, 403, 404, 503),
)
COSTS, USE = "budgets:read", "cloud-accounts:use"
Reader = Annotated[WorkspaceContext, requires_somewhere(COSTS)]
AccountUser = Annotated[WorkspaceContext, requires_somewhere(USE)]
OPENERS = {"aws": open_aws, "gcp": open_gcp}
ADVISORS = {"aws": aws_recommendations, "gcp": gcp_recommendations}


@router.get(
    "/cost-recommendations",
    operation_id="list_cost_recommendations",
    summary="Read-only cost recommendations of the workspace's own cloud accounts",
)
def list_cost_recommendations(
    context: Reader, _user: AccountUser, db: DbSession
) -> RecommendationsOut:
    """Only accounts the caller may use, through a binding they may read costs on."""
    repo = SqlCloudAccounts(db, context.workspace_id)

    def allows(project_id, environment_id) -> bool:
        return all(context.allows(p, project_id, environment_id) for p in (COSTS, USE))

    accounts = usable_accounts(repo.every(), repo.bindings_of, allows)
    found = recommend(accounts, OPENERS, ADVISORS)
    return RecommendationsOut(items=[AccountAdviceOut.of(advice) for advice in found])
