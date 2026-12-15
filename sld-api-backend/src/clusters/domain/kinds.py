# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What SLD lists in a cluster: one row per kind, with the API path it lives under and
the few fields a table shows. A new kind is a new row, not a new endpoint.

Kinds from an add-on (a CRD) carry its API group: a cluster without it answers 404,
which reads as "not installed". Secrets and config maps show key names, never values.
"""

from collections.abc import Callable
from dataclasses import dataclass

Summary = Callable[[dict], dict]


@dataclass(frozen=True)
class Kind:
    key: str
    api: str  # "/api/v1" or "/apis/<group>/<version>"
    plural: str
    namespaced: bool = True
    summary: Summary = lambda _item: {}
    scalable: bool = False  # has a /scale subresource and a restartable template


def _spec(item: dict) -> dict:
    return item.get("spec") or {}


def _status(item: dict) -> dict:
    return item.get("status") or {}


def condition(item: dict, name: str) -> str | None:
    found = (c for c in _status(item).get("conditions") or [] if c.get("type") == name)
    return next((c.get("status") for c in found), None)


def _images(item: dict) -> list[str]:
    pod = (_spec(item).get("template") or {}).get("spec") or {}
    return [c.get("image") for c in pod.get("containers") or []]


def _pod(item: dict) -> dict:
    statuses = _status(item).get("containerStatuses") or []
    return {
        "phase": _status(item).get("phase"),
        "ready": f"{sum(bool(s.get('ready')) for s in statuses)}/{len(statuses)}",
        "restarts": sum(s.get("restartCount", 0) for s in statuses),
        "node": _spec(item).get("nodeName"),
        "containers": [c.get("name") for c in _spec(item).get("containers") or []],
    }


def _replicated(item: dict) -> dict:
    status = _status(item)
    return {
        "replicas": _spec(item).get("replicas", 0),
        "ready": f"{status.get('readyReplicas', 0)}/{_spec(item).get('replicas', 0)}",
        "updated": status.get("updatedReplicas", 0),
        "images": _images(item),
    }


def _daemon(item: dict) -> dict:
    status = _status(item)
    return {
        "ready": f"{status.get('numberReady', 0)}/{status.get('desiredNumberScheduled', 0)}",
        "images": _images(item),
    }


def _service(item: dict) -> dict:
    ports = [f"{p.get('port')}/{p.get('protocol', 'TCP')}" for p in _spec(item).get("ports") or []]
    return {
        "type": _spec(item).get("type"),
        "cluster_ip": _spec(item).get("clusterIP"),
        "ports": ports,
    }


def _ingress(item: dict) -> dict:
    balancer = (_status(item).get("loadBalancer") or {}).get("ingress") or []
    return {
        "class": _spec(item).get("ingressClassName"),
        "hosts": [r.get("host") for r in _spec(item).get("rules") or [] if r.get("host")],
        "address": [b.get("ip") or b.get("hostname") for b in balancer],
    }


def _event(item: dict) -> dict:
    target = item.get("involvedObject") or {}
    return {
        "type": item.get("type"),
        "reason": item.get("reason"),
        "message": (item.get("message") or "")[:500],
        "object": f"{target.get('kind')}/{target.get('name')}",
        "count": item.get("count") or 1,
        "last": item.get("lastTimestamp") or (item.get("metadata") or {}).get("creationTimestamp"),
    }


def _node(item: dict) -> dict:
    labels = (item.get("metadata") or {}).get("labels") or {}
    prefix = "node-role.kubernetes.io/"
    capacity = _status(item).get("capacity") or {}
    return {
        "ready": condition(item, "Ready"),
        "roles": [k.removeprefix(prefix) for k in labels if k.startswith(prefix)],
        "version": (_status(item).get("nodeInfo") or {}).get("kubeletVersion"),
        "cpu": capacity.get("cpu"),
        "memory": capacity.get("memory"),
    }


def _keys(item: dict) -> dict:
    """Names only: a value never leaves the API."""
    names = {*(item.get("data") or {}), *(item.get("binaryData") or {})}
    return {"type": item.get("type"), "keys": sorted(names)}


def _job(item: dict) -> dict:
    return {
        "completions": f"{_status(item).get('succeeded', 0)}/{_spec(item).get('completions', 1)}",
        "failed": _status(item).get("failed", 0),
    }


def _cronjob(item: dict) -> dict:
    return {
        "schedule": _spec(item).get("schedule"),
        "suspended": bool(_spec(item).get("suspend")),
        "last": _status(item).get("lastScheduleTime"),
    }


def _controller(item: dict) -> dict:
    return {"controller": _spec(item).get("controller") or _spec(item).get("controllerName")}


def _phase(item: dict) -> dict:
    return {"phase": _status(item).get("phase")}


CORE_KINDS: tuple[Kind, ...] = (
    Kind("namespaces", "/api/v1", "namespaces", namespaced=False, summary=_phase),
    Kind("nodes", "/api/v1", "nodes", namespaced=False, summary=_node),
    Kind("deployments", "/apis/apps/v1", "deployments", summary=_replicated, scalable=True),
    Kind("statefulsets", "/apis/apps/v1", "statefulsets", summary=_replicated, scalable=True),
    Kind("daemonsets", "/apis/apps/v1", "daemonsets", summary=_daemon),
    Kind("pods", "/api/v1", "pods", summary=_pod),
    Kind("jobs", "/apis/batch/v1", "jobs", summary=_job),
    Kind("cronjobs", "/apis/batch/v1", "cronjobs", summary=_cronjob),
    Kind("services", "/api/v1", "services", summary=_service),
    Kind("ingresses", "/apis/networking.k8s.io/v1", "ingresses", summary=_ingress),
    Kind("ingressclasses", "/apis/networking.k8s.io/v1", "ingressclasses", False, _controller),
    Kind("events", "/api/v1", "events", summary=_event),
    Kind("configmaps", "/api/v1", "configmaps", summary=_keys),
    Kind("secrets", "/api/v1", "secrets", summary=_keys),
)
