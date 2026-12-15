# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Reads of a cluster: its version, any kind of the catalogue, pod logs, usage,
add-ons and Helm releases. Every name that reaches an API path was validated first."""

import base64
import json
import zlib

from src.clusters.application.dto import (
    AddonOut,
    ClusterInfo,
    HelmRelease,
    LogsOut,
    ResourceList,
    ResourceRow,
    UsageOut,
    UsageRow,
)
from src.clusters.application.ports import ClusterApi
from src.clusters.domain.catalog import ADDONS, KINDS, detected
from src.clusters.domain.kinds import Kind
from src.shared_kernel.domain.errors import NotFoundError, ValidationFailedError

LIST_LIMIT = 500
LOG_LINES = 1000
LOG_BYTES = 512 * 1024
MAX_RELEASE = 4 * 1024 * 1024
METRICS = "/apis/metrics.k8s.io/v1beta1"


def kind_of(key: str) -> Kind:
    kind = KINDS.get(key)
    if kind is None:
        raise ValidationFailedError(f"unknown kind {key!r}", "KIND_UNKNOWN")
    return kind


def collection(kind: Kind, namespace: str | None) -> str:
    inside = f"/namespaces/{namespace}" if kind.namespaced and namespace else ""
    return f"{kind.api}{inside}/{kind.plural}"


def _row(kind: Kind, item: dict) -> ResourceRow:
    meta = item.get("metadata") or {}
    return ResourceRow(
        name=meta.get("name", ""),
        namespace=meta.get("namespace"),
        created=meta.get("creationTimestamp"),
        fields=kind.summary(item),
    )


def cluster_info(api: ClusterApi) -> ClusterInfo:
    version = api.get("/version")
    nodes = api.get("/api/v1/nodes", {"limit": LIST_LIMIT}).get("items") or []
    spaces = api.get("/api/v1/namespaces", {"limit": LIST_LIMIT}).get("items") or []
    return ClusterInfo(
        version=version.get("gitVersion"),
        platform=version.get("platform"),
        nodes=len(nodes),
        namespaces=sorted((n.get("metadata") or {}).get("name", "") for n in spaces),
    )


def list_kind(
    api: ClusterApi, key: str, namespace: str | None, selector: str | None
) -> ResourceList:
    kind = kind_of(key)
    params = {"limit": LIST_LIMIT} | ({"labelSelector": selector} if selector else {})
    try:
        found = api.get(collection(kind, namespace), params)
    except NotFoundError:  # the cluster does not serve the kind: an add-on is missing
        return ResourceList(kind=key, installed=False, items=[], truncated=False)
    items = [_row(kind, item) for item in found.get("items") or []]
    more = bool((found.get("metadata") or {}).get("continue"))
    return ResourceList(kind=key, installed=True, items=items, truncated=more)


def pod_logs(
    api: ClusterApi, namespace: str, pod: str, container: str | None, previous: bool
) -> LogsOut:
    params = {"tailLines": LOG_LINES, "limitBytes": LOG_BYTES, "timestamps": "true"}
    params |= ({"container": container} if container else {}) | (
        {"previous": "true"} if previous else {}
    )
    text = api.text(f"/api/v1/namespaces/{namespace}/pods/{pod}/log", params)
    return LogsOut(text=text, truncated=len(text.encode()) >= LOG_BYTES)


def _usage(item: dict) -> UsageRow:
    meta = item.get("metadata") or {}
    usage = item.get("usage") or {}
    if not usage:  # pods report per container
        parts = [c.get("usage") or {} for c in item.get("containers") or []]
        usage = {
            "cpu": " + ".join(p.get("cpu", "0") for p in parts),
            "memory": " + ".join(p.get("memory", "0") for p in parts),
        }
    return UsageRow(
        name=meta.get("name", ""),
        namespace=meta.get("namespace"),
        cpu=usage.get("cpu"),
        memory=usage.get("memory"),
    )


def usage(api: ClusterApi, namespace: str | None) -> UsageOut:
    pods_path = f"{METRICS}/namespaces/{namespace}/pods" if namespace else f"{METRICS}/pods"
    try:
        nodes = api.get(f"{METRICS}/nodes").get("items") or []
        pods = api.get(pods_path, {"limit": LIST_LIMIT}).get("items") or []
    except NotFoundError:
        return UsageOut(available=False, nodes=[], pods=[])
    return UsageOut(
        available=True, nodes=[_usage(n) for n in nodes], pods=[_usage(p) for p in pods]
    )


def _served_groups(api: ClusterApi) -> set[str]:
    groups = api.get("/apis").get("groups") or []
    return {g.get("name") for g in groups}


def _workload_names(api: ClusterApi) -> list[str]:
    found = api.get("/apis/apps/v1/deployments", {"limit": LIST_LIMIT}).get("items") or []
    found += api.get("/apis/apps/v1/daemonsets", {"limit": LIST_LIMIT}).get("items") or []
    return [(w.get("metadata") or {}).get("name", "") for w in found]


def addons(api: ClusterApi) -> list[AddonOut]:
    groups, workloads = _served_groups(api), _workload_names(api)
    return [
        AddonOut(
            key=a.key,
            capability=a.capability,
            installed=detected(a, groups, workloads),
            kinds=list(a.kinds),
        )
        for a in ADDONS
    ]


def _bounded(packed: bytes) -> bytes:
    """Gunzip with a hard output cap: a release is the tenant's data, maybe a bomb."""
    if packed[:2] != b"\x1f\x8b":
        return packed[:MAX_RELEASE]
    inflater = zlib.decompressobj(16 + zlib.MAX_WBITS)
    found = inflater.decompress(packed, MAX_RELEASE)
    if inflater.unconsumed_tail:
        raise ValueError("release record too large")
    return found


def _chart(secret: dict) -> dict:
    """The chart's name and app version from the release record; nothing else of it
    (its values may hold secrets) leaves this function."""
    try:
        packed = base64.b64decode(base64.b64decode((secret.get("data") or {}).get("release", "")))
        record = json.loads(_bounded(packed))
    except ValueError, OSError, EOFError, zlib.error:
        return {}
    meta = (record.get("chart") or {}).get("metadata") or {}
    info = record.get("info") or {}
    return {
        "chart": f"{meta.get('name')}-{meta.get('version')}",
        "app": meta.get("appVersion"),
        "updated": info.get("last_deployed"),
    }


def helm_releases(api: ClusterApi, namespace: str | None) -> list[HelmRelease]:
    path = f"/api/v1/namespaces/{namespace}/secrets" if namespace else "/api/v1/secrets"
    found = api.get(path, {"labelSelector": "owner=helm", "limit": LIST_LIMIT}).get("items") or []
    latest: dict[tuple, dict] = {}
    for secret in found:
        labels = (secret.get("metadata") or {}).get("labels") or {}
        key = ((secret.get("metadata") or {}).get("namespace"), labels.get("name"))
        if int(labels.get("version", 0)) >= int(
            (latest.get(key) or {}).get("labels", {}).get("version", -1)
        ):
            latest[key] = {"labels": labels, "secret": secret}
    return [
        _release(ns, entry) for (ns, _), entry in sorted(latest.items(), key=lambda e: str(e[0]))
    ]


def _release(namespace: str, entry: dict) -> HelmRelease:
    labels, chart = entry["labels"], _chart(entry["secret"])
    return HelmRelease(
        name=labels.get("name", ""),
        namespace=namespace or "",
        revision=int(labels.get("version", 0)),
        status=labels.get("status"),
        chart=chart.get("chart"),
        app_version=chart.get("app"),
        updated=chart.get("updated"),
        deployment=labels.get("sld-deployment"),
    )
