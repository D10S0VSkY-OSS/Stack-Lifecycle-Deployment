# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Which cloud a deployment runs on, and with which engine: derived, never stored.

The cloud is the provider of the account the deployment binds: the stack's name prefix
picks it (aws_/gcp_/azure_/vps_/k8s_), exactly as the job's credentials are resolved. A `custom_`
stack, or one with no prefix, falls back to the stack's icon.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

CLOUDS = ("aws", "gcp", "azure", "vps", "kubernetes", "vsphere", "other")
ENGINES = (
    "terraform", "tofu", "terragrunt", "pulumi", "cloudformation", "cdk", "ansible", "helm",
    "kustomize",
)  # fmt: skip
DEFAULT_ENGINE = "terraform"
# The account providers a prefix selects, in the order the job resolves them.
PREFIX_CLOUDS = ("aws", "gcp", "azure", "vps", "kubernetes", "vsphere")  # vps: servers over SSH
ICON_CLOUDS: Mapping[str, str] = {
    "aws": "aws",
    "gcp": "gcp",
    "azure": "azure",
    "kubernetes": "kubernetes",
    "helm": "kubernetes",
}


@dataclass(frozen=True)
class Kind:
    cloud: str
    engine: str


Prefixes = Mapping[str, Sequence[str]]  # cloud -> name fragments (config/api.py *_PREFIX)


def cloud_of(stack_name: str, icon: str | None, prefixes: Prefixes) -> str:
    name = (stack_name or "").lower()
    by_prefix = next(
        (cloud for cloud in PREFIX_CLOUDS if any(p in name for p in prefixes.get(cloud, ()))),
        None,
    )
    return by_prefix or ICON_CLOUDS.get(icon or "", "other")


def engine_of(iac_type: str | None) -> str:
    return iac_type or DEFAULT_ENGINE
