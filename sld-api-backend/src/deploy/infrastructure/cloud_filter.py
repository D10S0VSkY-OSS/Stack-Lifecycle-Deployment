# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""deploy/domain/cloud.py as SQL, so `?cloud=` and `?engine=` filter in the database."""

from dataclasses import dataclass

from sqlalchemy import and_, case, func, literal, or_

from config.api import settings
from src.deploy.domain.cloud import (
    DEFAULT_ENGINE,
    ICON_CLOUDS,
    PREFIX_CLOUDS,
    Kind,
    cloud_of,
    engine_of,
)
from src.deploy.infrastructure.models import Deploy
from src.stacks.infrastructure.models import Stack

PREFIXES = {
    "aws": settings.AWS_PREFIX,
    "gcp": settings.GCLOUD_PREFIX,
    "azure": settings.AZURE_PREFIX,
    "vps": settings.VPS_PREFIX,
    "kubernetes": settings.KUBE_PREFIX,
    "vsphere": settings.VSPHERE_PREFIX,
}


@dataclass(frozen=True)
class StackFacts:
    icon: str | None
    iac_type: str | None


def kind_of(stack_name: str, facts: StackFacts | None) -> Kind:
    found = facts or StackFacts(None, None)
    return Kind(cloud_of(stack_name, found.icon, PREFIXES), engine_of(found.iac_type))


def with_stack(query):
    """Each deployment beside its stack (same workspace); a missing stack gives NULLs."""
    on = and_(Stack.workspace_id == Deploy.workspace_id, Stack.stack_name == Deploy.stack_name)
    return query.outerjoin(Stack, on)


def cloud_column():
    name = func.lower(func.coalesce(Deploy.stack_name, ""))
    by_prefix = [
        (or_(*(name.like(f"%{p.lower()}%") for p in PREFIXES[cloud])), literal(cloud))
        for cloud in PREFIX_CLOUDS
    ]
    by_icon = [(Stack.icon == icon, literal(cloud)) for icon, cloud in ICON_CLOUDS.items()]
    return case(*by_prefix, *by_icon, else_=literal("other"))


def engine_column():
    return func.coalesce(Stack.iac_type, DEFAULT_ENGINE)
