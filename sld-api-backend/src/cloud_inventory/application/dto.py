# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""DTOs of a read-only cloud inventory."""

from pydantic import BaseModel


class InventoryRow(BaseModel):
    """A projection: no attribute beyond these ever leaves the worker."""

    id: str
    name: str
    type: str
    location: str
    state: str
    tags: dict[str, str]


class InventoryOut(BaseModel):
    provider: str
    resource: str
    total: int
    shown: int
    items: list[InventoryRow]


class InventoryCatalogOut(BaseModel):
    """The resource keys each provider can list."""

    resources: dict[str, list[str]]
