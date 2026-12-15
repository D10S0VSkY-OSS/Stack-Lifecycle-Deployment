# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Every kind SLD lists, and the add-ons it recognises in a cluster.

An add-on is a capability, detected by an API group it serves (its CRDs) or by a
workload it runs (a controller without CRDs). The same capability may have several
implementations (ingress: four controllers); the UI shows the capability.
"""

from dataclasses import dataclass

from src.clusters.domain.addon_kinds import ADDON_KINDS
from src.clusters.domain.kinds import CORE_KINDS, Kind

KINDS: dict[str, Kind] = {k.key: k for k in (*CORE_KINDS, *ADDON_KINDS)}


@dataclass(frozen=True)
class Addon:
    key: str  # the implementation
    capability: str
    groups: tuple[str, ...] = ()  # any of these API groups served: installed
    workloads: tuple[str, ...] = ()  # or a deployment whose name holds one of these
    kinds: tuple[str, ...] = ()  # what to browse once installed


ADDONS: tuple[Addon, ...] = (
    Addon("karpenter", "node-autoscaling", ("karpenter.sh",), kinds=("nodepools", "nodeclaims")),
    Addon("cluster-autoscaler", "node-autoscaling", workloads=("cluster-autoscaler",)),
    Addon("external-dns", "dns", ("externaldns.k8s.io",), ("external-dns",)),
    Addon(
        "cert-manager",
        "certificates",
        ("cert-manager.io",),
        kinds=("certificates", "clusterissuers", "issuers"),
    ),
    Addon(
        "external-secrets",
        "secret-sync",
        ("external-secrets.io",),
        kinds=("externalsecrets", "clustersecretstores"),
    ),
    Addon("ingress-nginx", "ingress", workloads=("ingress-nginx",), kinds=("ingresses",)),
    Addon("traefik", "ingress", ("traefik.io", "traefik.containo.us"), ("traefik",)),
    Addon("envoy-gateway", "ingress", ("gateway.envoyproxy.io",), ("envoy-gateway",)),
    Addon("cilium", "ingress", ("cilium.io",), ("cilium-operator",)),
    Addon(
        "gateway-api",
        "gateway-api",
        ("gateway.networking.k8s.io",),
        kinds=("gatewayclasses", "gateways", "httproutes"),
    ),
    Addon(
        "kyverno",
        "policies",
        ("kyverno.io",),
        kinds=("clusterpolicies", "policyreports", "clusterpolicyreports"),
    ),
    Addon(
        "trivy-operator",
        "vulnerabilities",
        ("aquasecurity.github.io",),
        kinds=("vulnerabilityreports",),
    ),
    Addon("opencost", "cost", workloads=("opencost",)),
    Addon("metrics-server", "metrics", ("metrics.k8s.io",)),
    Addon(
        "prometheus-operator",
        "alerts",
        ("monitoring.coreos.com",),
        kinds=("prometheusrules",),
    ),
)


def detected(addon: Addon, groups: set[str], workloads: list[str]) -> bool:
    by_group = any(g in groups for g in addon.groups)
    return by_group or any(w in name for w in addon.workloads for name in workloads)
