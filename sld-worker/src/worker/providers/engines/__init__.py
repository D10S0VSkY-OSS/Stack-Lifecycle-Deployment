# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Dispatch table: `iac_type` -> engine. A new engine is one entry here."""

from src.worker.domain.interfaces.engine import EngineOptionsError, IacEngine
from src.worker.providers.engines.ansible import AnsibleEngine
from src.worker.providers.engines.cdk import CdkEngine
from src.worker.providers.engines.cloudformation import CloudFormationEngine
from src.worker.providers.engines.hashicorp import HashicorpEngine
from src.worker.providers.engines.helm import HelmEngine
from src.worker.providers.engines.kustomize import KustomizeEngine
from src.worker.providers.engines.pulumi import PulumiEngine
from src.worker.providers.engines.terragrunt import TerragruntEngine

ENGINES: dict[str, IacEngine] = {
    "terraform": HashicorpEngine("terraform"),
    "tofu": HashicorpEngine("tofu"),
    "terragrunt": TerragruntEngine(),
    "cloudformation": CloudFormationEngine(),
    "pulumi": PulumiEngine(),
    "cdk": CdkEngine(),
    "ansible": AnsibleEngine(),
    "helm": HelmEngine(),
    "kustomize": KustomizeEngine(),
}


def engine_for(iac_type: str | None) -> IacEngine:
    try:
        return ENGINES[(iac_type or "terraform").lower()]
    except KeyError:
        known = sorted(ENGINES)
        raise EngineOptionsError(f"Unknown iac_type {iac_type!r}; use one of {known}") from None
