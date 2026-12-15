# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What powering a deployment off or on would touch: a dry run from its stored state."""

from pydantic import BaseModel, Field

from src.deploy.domain.power import targets_of


class PowerTargetOut(BaseModel):
    address: str
    type: str
    id: str
    effect: str = Field(description="stop, scale_to_zero, or unsupported (never touched)")


class PowerPlanOut(BaseModel):
    deployment_id: str
    power_status: str | None = Field(description="on, off, partial, unknown; null = never")
    resources: list[PowerTargetOut]


def power_plan(row, state: dict | None) -> PowerPlanOut:
    targets = [PowerTargetOut(**vars(target)) for target in targets_of(state)]
    return PowerPlanOut(deployment_id=str(row.id), power_status=row.power_status, resources=targets)
