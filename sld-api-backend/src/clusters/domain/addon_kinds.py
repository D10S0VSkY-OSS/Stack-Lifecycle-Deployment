# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Kinds an add-on brings (CRDs): gateways and routes, certificates and issuers, synced
secrets, policies and their reports, vulnerability reports, node pools, alert rules.
A cluster without the add-on answers 404 for its kind: "not installed"."""

from src.clusters.domain.kinds import Kind, condition


def _spec(item: dict) -> dict:
    return item.get("spec") or {}


def _status(item: dict) -> dict:
    return item.get("status") or {}


def _first_key(value: dict | None) -> str | None:
    return next(iter(value or {}), None)


def _gateway(item: dict) -> dict:
    listeners = _spec(item).get("listeners") or []
    return {
        "class": _spec(item).get("gatewayClassName"),
        "listeners": [
            f"{x.get('protocol')}:{x.get('port')} {x.get('hostname') or '*'}" for x in listeners
        ],
        "programmed": condition(item, "Programmed"),
    }


def _route(item: dict) -> dict:
    parents = _status(item).get("parents") or [{}]
    accepted = (c for c in parents[0].get("conditions") or [] if c.get("type") == "Accepted")
    return {
        "hostnames": _spec(item).get("hostnames") or [],
        "parents": [p.get("name") for p in _spec(item).get("parentRefs") or []],
        "accepted": next((c.get("status") for c in accepted), None),
    }


def _gateway_class(item: dict) -> dict:
    return {
        "controller": _spec(item).get("controllerName"),
        "accepted": condition(item, "Accepted"),
    }


def _certificate(item: dict) -> dict:
    return {
        "ready": condition(item, "Ready"),
        "dns_names": _spec(item).get("dnsNames") or [],
        "issuer": (_spec(item).get("issuerRef") or {}).get("name"),
        "not_after": _status(item).get("notAfter"),
        "renewal": _status(item).get("renewalTime"),
    }


def _issuer(item: dict) -> dict:
    return {
        "ready": condition(item, "Ready"),
        "type": _first_key(_spec(item)),
        "server": (_spec(item).get("acme") or {}).get("server"),
    }


def _external_secret(item: dict) -> dict:
    return {
        "ready": condition(item, "Ready"),
        "store": (_spec(item).get("secretStoreRef") or {}).get("name"),
        "refreshed": _status(item).get("refreshTime"),
    }


def _secret_store(item: dict) -> dict:
    return {"ready": condition(item, "Ready"), "provider": _first_key(_spec(item).get("provider"))}


def _policy_report(item: dict) -> dict:
    summary = item.get("summary") or {}
    return {k: summary.get(k, 0) for k in ("pass", "fail", "warn", "error", "skip")}


def _policy(item: dict) -> dict:
    return {
        "ready": condition(item, "Ready"),
        "action": _spec(item).get("validationFailureAction"),
        "rules": len(_spec(item).get("rules") or []),
    }


def _vulnerability_report(item: dict) -> dict:
    report = item.get("report") or {}
    artifact = report.get("artifact") or {}
    summary = report.get("summary") or {}
    counts = {k: summary.get(f"{k}Count", 0) for k in ("critical", "high", "medium", "low")}
    return {"image": f"{artifact.get('repository')}:{artifact.get('tag')}", **counts}


def _node_pool(item: dict) -> dict:
    return {
        "ready": condition(item, "Ready"),
        "nodes": (_status(item).get("resources") or {}).get("nodes"),
        "limits": _spec(item).get("limits") or {},
    }


def _node_claim(item: dict) -> dict:
    labels = (item.get("metadata") or {}).get("labels") or {}
    return {
        "ready": condition(item, "Ready"),
        "instance_type": labels.get("node.kubernetes.io/instance-type"),
        "node": _status(item).get("nodeName"),
    }


def _alert_rules(item: dict) -> dict:
    groups = _spec(item).get("groups") or []
    alerts = [r.get("alert") for g in groups for r in g.get("rules") or [] if r.get("alert")]
    return {"groups": len(groups), "alerts": alerts[:50]}


GATEWAY = "/apis/gateway.networking.k8s.io/v1"
CERTS = "/apis/cert-manager.io/v1"
ESO = "/apis/external-secrets.io/v1"
REPORTS = "/apis/wgpolicyk8s.io/v1alpha2"
VULNS = "/apis/aquasecurity.github.io/v1alpha1"
KARPENTER = "/apis/karpenter.sh/v1"

ADDON_KINDS: tuple[Kind, ...] = (
    Kind("gateways", GATEWAY, "gateways", summary=_gateway),
    Kind("httproutes", GATEWAY, "httproutes", summary=_route),
    Kind("gatewayclasses", GATEWAY, "gatewayclasses", namespaced=False, summary=_gateway_class),
    Kind("certificates", CERTS, "certificates", summary=_certificate),
    Kind("issuers", CERTS, "issuers", summary=_issuer),
    Kind("clusterissuers", CERTS, "clusterissuers", namespaced=False, summary=_issuer),
    Kind("externalsecrets", ESO, "externalsecrets", summary=_external_secret),
    Kind("clustersecretstores", ESO, "clustersecretstores", False, _secret_store),
    Kind("clusterpolicies", "/apis/kyverno.io/v1", "clusterpolicies", False, _policy),
    Kind("policyreports", REPORTS, "policyreports", summary=_policy_report),
    Kind("clusterpolicyreports", REPORTS, "clusterpolicyreports", False, _policy_report),
    Kind("vulnerabilityreports", VULNS, "vulnerabilityreports", summary=_vulnerability_report),
    Kind("nodepools", KARPENTER, "nodepools", namespaced=False, summary=_node_pool),
    Kind("nodeclaims", KARPENTER, "nodeclaims", namespaced=False, summary=_node_claim),
    Kind(
        "prometheusrules", "/apis/monitoring.coreos.com/v1", "prometheusrules", summary=_alert_rules
    ),
)
