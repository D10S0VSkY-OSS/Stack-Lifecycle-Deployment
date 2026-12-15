# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A deployment's guards as sub-resources: protection and the approval requirement.

Not fields of PATCH /deployments/{id}: that refuses a protected deployment, so it could
never lift its own protection.
"""

from typing import Annotated

from fastapi import APIRouter

from src.deploy.application import deployments as use_cases
from src.deploy.application.dto import ApprovalRequirementIn, DeploymentOut, ProtectionIn
from src.deploy.infrastructure.http.routes import DeploymentRef, scoped
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Deployments"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Writer = Annotated[WorkspaceContext, requires_somewhere("deployments:write")]


@router.put(
    "/deployments/{deployment_id}/protection",
    operation_id="set_deployment_protection",
    summary="Protect a deployment from change, destroy and delete, or lift it",
)
def set_deployment_protection(
    deployment_id: DeploymentRef, data: ProtectionIn, context: Writer, db: DbSession
) -> DeploymentOut:
    repo = scoped(db, context, "deployments:write")
    return use_cases.protect(repo, context, deployment_id, data.protected)


@router.put(
    "/deployments/{deployment_id}/approval-requirement",
    operation_id="set_deployment_approval_requirement",
    summary="Require an approval before each apply; only an approver lifts it",
)
def set_deployment_approval_requirement(
    deployment_id: DeploymentRef, data: ApprovalRequirementIn, context: Writer, db: DbSession
) -> DeploymentOut:
    repo = scoped(db, context, "deployments:write")
    return use_cases.require_approval(repo, context, deployment_id, data.requires_approval)
