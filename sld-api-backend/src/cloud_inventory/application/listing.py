# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""List one kind of resource in a cloud account, read-only, as the caller.

The account binding must exist in the caller's workspace with an environment, and the
caller needs cloud-accounts:use where it is bound: the listing runs with its credentials.
"""

from typing import Protocol

from src.cloud_inventory.application.dto import InventoryCatalogOut, InventoryOut
from src.cloud_inventory.domain.resources import RESOURCES, resource_type


class InventoryQueue(Protocol):
    def listing(self, payload: dict) -> dict:
        """The worker's answer {total, items}; raises UnavailableError when it cannot."""
        ...


def catalog() -> InventoryCatalogOut:
    return InventoryCatalogOut(resources={p: sorted(keys) for p, keys in RESOURCES.items()})


def inventory(queue: InventoryQueue, binding, account, provider: str, key: str) -> InventoryOut:
    """binding: the caller's checked binding; account: its v1 row (id = legacy id)."""
    payload = {
        "workspace_id": str(binding.workspace_id),
        "provider": provider,
        "account_id": account.id,
        "resource": resource_type(provider, key),
    }
    found = queue.listing(payload)
    items = found.get("items") or []
    return InventoryOut(
        provider=provider, resource=key, total=found.get("total", len(items)),
        shown=len(items), items=items,
    )  # fmt: skip
