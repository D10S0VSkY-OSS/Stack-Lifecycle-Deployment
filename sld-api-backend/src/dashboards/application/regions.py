# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Deployments counted by cloud region and provider: the world map of the overview.

The region is read from the deployment's own variables (`region`, `aws_region`…), else
its cloud account's region, else the default of its stack's region variable; only that
value leaves, and only when it looks like a region code. Anything else is unknown."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass

from pydantic import BaseModel

REGION_KEYS = ("region", "aws_region", "gcp_region", "azure_region", "location")
REGION_SHAPE = re.compile(r"^[a-z][a-z0-9-]{1,39}$")
UNKNOWN = "unknown"
MAX_LISTED = 20
"""Deployments named per region; the count still covers all of them."""


@dataclass(frozen=True)
class Placed:
    id: int
    name: str
    environment: str | None
    provider: str
    region: str


def region_code(value: object) -> str | None:
    """A lower-case region code (Azure's "West Europe" too); None when it is not one."""
    if not isinstance(value, str):
        return None
    code = value.strip().lower().replace(" ", "")
    return code if REGION_SHAPE.match(code) else None


def region_of(variables: object) -> str:
    """The first region-like variable, as a region code; unknown when none is one."""
    if not isinstance(variables, dict):
        return UNKNOWN
    found = next((variables[k] for k in REGION_KEYS if isinstance(variables.get(k), str)), "")
    return region_code(found) or UNKNOWN


def located(variables: object, *fallbacks: object) -> str:
    """The deployment's own region, else the first fallback that is a region code."""
    own = region_of(variables)
    return next((c for c in map(region_code, fallbacks) if c), UNKNOWN) if own == UNKNOWN else own


class RegionDeploymentOut(BaseModel):
    id: int
    name: str
    environment: str | None


class RegionOut(BaseModel):
    region: str
    provider: str
    deployments: int
    items: list[RegionDeploymentOut]


class RegionsOut(BaseModel):
    """Most used first; `region` is `unknown` when no variable names one."""

    items: list[RegionOut]


def by_region(placed: list[Placed]) -> RegionsOut:
    groups: defaultdict[tuple[str, str], list[Placed]] = defaultdict(list)
    for deployment in placed:
        groups[(deployment.region, deployment.provider)].append(deployment)
    ranked = sorted(groups.items(), key=lambda group: (-len(group[1]), group[0]))
    return RegionsOut(
        items=[
            RegionOut(
                region=region,
                provider=provider,
                deployments=len(found),
                items=[
                    RegionDeploymentOut(id=d.id, name=d.name, environment=d.environment)
                    for d in found[:MAX_LISTED]
                ],
            )
            for (region, provider), found in ranked
        ]
    )
