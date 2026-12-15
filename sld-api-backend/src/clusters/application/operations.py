# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Changes to a cluster: scale, rolling restart, delete a pod, apply manifests.

What the token may do is the cluster's RBAC to decide; SLD only checks names before
they reach a path. Manifests go through server-side apply as field manager `sld`,
dry run by default; a conflict with another manager is refused, never forced.
"""

import re

import yaml

from src.clusters.application.browse import kind_of
from src.clusters.application.dto import AppliedObject, ApplyOut
from src.clusters.application.ports import APPLY, MERGE, ClusterApi
from src.shared_kernel.domain.clock import utc_iso, utc_now
from src.shared_kernel.domain.errors import ValidationFailedError

MAX_DOCUMENTS = 50
NAME = re.compile(r"[a-z0-9]([-a-z0-9.]{0,251}[a-z0-9])?")
LABEL = re.compile(r"[a-z0-9]([-a-z0-9]{0,61}[a-z0-9])?")
_DNS = r"[a-z0-9]([-a-z0-9]{0,61}[a-z0-9])?"
GROUP_VERSION = re.compile(rf"({_DNS}(\.{_DNS})*/)?v[0-9]{{1,3}}((alpha|beta)[0-9]{{1,3}})?")
KIND = re.compile(r"[A-Z][A-Za-z0-9]{0,62}")
RESTARTED_AT = "kubectl.kubernetes.io/restartedAt"


def _scalable(key: str):
    kind = kind_of(key)
    if not kind.scalable:
        raise ValidationFailedError(f"{key} cannot be scaled or restarted", "KIND_NOT_SCALABLE")
    return kind


def scale(api: ClusterApi, key: str, namespace: str, name: str, replicas: int) -> None:
    kind = _scalable(key)
    path = f"{kind.api}/namespaces/{namespace}/{kind.plural}/{name}/scale"
    api.patch(path, {"spec": {"replicas": replicas}}, MERGE)


def restart(api: ClusterApi, key: str, namespace: str, name: str) -> None:
    """What `kubectl rollout restart` does: a new template annotation rolls the pods."""
    kind = _scalable(key)
    stamp = {
        "spec": {"template": {"metadata": {"annotations": {RESTARTED_AT: utc_iso(utc_now())}}}}
    }
    api.patch(f"{kind.api}/namespaces/{namespace}/{kind.plural}/{name}", stamp, MERGE)


def delete_pod(api: ClusterApi, namespace: str, name: str) -> None:
    api.delete(f"/api/v1/namespaces/{namespace}/pods/{name}")


def _documents(manifest: str) -> list[dict]:
    try:
        found = [d for d in yaml.safe_load_all(manifest) if d is not None]
    except yaml.YAMLError as err:
        raise ValidationFailedError(
            f"the manifest is not YAML: {err}"[:300], "MANIFEST_INVALID"
        ) from None
    if not found or len(found) > MAX_DOCUMENTS or not all(isinstance(d, dict) for d in found):
        raise ValidationFailedError(f"1 to {MAX_DOCUMENTS} objects, each a map", "MANIFEST_INVALID")
    return found


def _identity(document: dict) -> tuple[str, str, str, str | None]:
    meta = document.get("metadata") if isinstance(document.get("metadata"), dict) else {}
    group_version, kind = str(document.get("apiVersion", "")), str(document.get("kind", ""))
    name, namespace = str(meta.get("name", "")), meta.get("namespace")
    valid = GROUP_VERSION.fullmatch(group_version) and KIND.fullmatch(kind) and NAME.fullmatch(name)
    if not valid or (namespace is not None and not LABEL.fullmatch(str(namespace))):
        raise ValidationFailedError(
            "each object needs apiVersion, kind and a valid metadata.name", "MANIFEST_INVALID"
        )
    return group_version, kind, name, namespace


def _resource(api: ClusterApi, group_version: str, kind: str) -> dict:
    base = f"/apis/{group_version}" if "/" in group_version else f"/api/{group_version}"
    served = api.get(base).get("resources") or []
    match = (r for r in served if r.get("kind") == kind and "/" not in r.get("name", ""))
    found = next(match, None)
    if found is None:
        raise ValidationFailedError(
            f"the cluster does not serve {kind} in {group_version}", "MANIFEST_INVALID"
        )
    return {"base": base, "plural": found["name"], "namespaced": bool(found.get("namespaced"))}


def apply_manifest(api: ClusterApi, manifest: str, dry_run: bool) -> ApplyOut:
    params = {"fieldManager": "sld"} | ({"dryRun": "All"} if dry_run else {})
    applied = []
    for document in _documents(manifest):
        group_version, kind, name, namespace = _identity(document)
        where = _resource(api, group_version, kind)
        namespace = (namespace or "default") if where["namespaced"] else None
        inside = f"/namespaces/{namespace}" if namespace else ""
        path = f"{where['base']}{inside}/{where['plural']}/{name}"
        api.patch(path, document, APPLY, params)  # JSON is YAML
        applied.append(AppliedObject(kind=kind, name=name, namespace=namespace))
    return ApplyOut(dry_run=dry_run, objects=applied)
