# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/cloud-inventory of /api/v2: what a cloud account holds, read-only.

Listing uses the account's credentials, so it needs cloud-accounts:use where the binding
is (project and environment), like any job that runs with them. Nothing is stored.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path

from src.cloud_accounts.infrastructure import v1_accounts
from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow
from src.cloud_inventory.application import listing
from src.cloud_inventory.application.dto import InventoryCatalogOut, InventoryOut
from src.cloud_inventory.infrastructure.inventory_queue import CeleryInventoryQueue
from src.shared_kernel.domain.errors import NotFoundError
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.application.guards import require
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere
from src.tenancy.infrastructure.v1_scope import bind_workspace

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Cloud inventory"],
    responses=error_responses(401, 403, 404, 422, 503),
)
User = Annotated[WorkspaceContext, requires_somewhere("cloud-accounts:use")]
Provider = Annotated[Literal["aws", "gcp", "azure"], Path(description="cloud provider")]
BindingRef = Annotated[int, Path(ge=1, description="the binding's legacy id")]
ResourceKey = Annotated[str, Path(max_length=40, pattern=r"^[a-z-]+$", description="resource type")]


def inventory_queue() -> CeleryInventoryQueue:
    return CeleryInventoryQueue()


@router.get(
    "/cloud-inventory",
    operation_id="list_inventory_resources",
    summary="The resource kinds each cloud can list",
)
def list_inventory_resources(context: User) -> InventoryCatalogOut:
    return listing.catalog()


@router.get(
    "/cloud-inventory/{provider}/{binding_id}/{resource}",
    operation_id="list_cloud_resources",
    summary="List one kind of resource in a cloud account, read-only",
)
def list_cloud_resources(
    provider: Provider,
    binding_id: BindingRef,
    resource: ResourceKey,
    context: User,
    db: DbSession,
    queue: Annotated[CeleryInventoryQueue, Depends(inventory_queue)],
) -> InventoryOut:
    binding = (
        db.query(CloudAccountBindingRow)
        .filter_by(workspace_id=context.workspace_id, provider=provider, legacy_id=binding_id)
        .first()
    )
    if binding is None or binding.environment_id is None:
        raise NotFoundError("no such cloud account binding")
    require(context, "cloud-accounts:use", binding.project_id, binding.environment_id)
    bind_workspace(db, context.workspace_id)  # v1 rows resolve through it
    account = v1_accounts.find(db, provider, binding_id)
    if account is None:
        raise NotFoundError("no such cloud account binding")
    return listing.inventory(queue, binding, account, provider, resource)
