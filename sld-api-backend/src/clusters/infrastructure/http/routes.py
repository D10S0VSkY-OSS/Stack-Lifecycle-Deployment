# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/clusters of /api/v2: the workspace's Kubernetes accounts, read-only
here; they are added, changed and removed in Providers (cloud-accounts)."""

from typing import Annotated

from fastapi import APIRouter, Path

from src.clusters.application import clusters as use_cases
from src.clusters.application.dto import LABEL, NAME, ClusterOut
from src.clusters.infrastructure.account_clusters import AccountClusters
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Clusters"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires("clusters:read")]
ClusterRef = Annotated[str, Path(max_length=36, description="Kubernetes account id")]
ObjectName = Annotated[str, Path(pattern=NAME, max_length=253, description="object name")]
Namespace = Annotated[str, Path(pattern=LABEL, max_length=63, description="Kubernetes namespace")]
EVERYWHERE = ["*"]


def repo_of(db, context: WorkspaceContext) -> AccountClusters:
    return AccountClusters(db, context.workspace_id)


@router.get("/clusters", operation_id="list_clusters", summary="The workspace's clusters")
def list_clusters(context: Reader, db: DbSession) -> list[ClusterOut]:
    return use_cases.list_clusters(repo_of(db, context))


@router.get("/clusters/{cluster_id}", operation_id="get_cluster", summary="One cluster")
def get_cluster(cluster_id: ClusterRef, context: Reader, db: DbSession) -> ClusterOut:
    return ClusterOut.of(use_cases.found(repo_of(db, context), cluster_id))
