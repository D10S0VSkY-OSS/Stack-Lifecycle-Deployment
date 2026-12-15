# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/clusters/{id}/... of /api/v2: what runs in a cluster, and the few
changes SLD makes to it. Reads need clusters:read; changes clusters:operate (any
manifest: clusters:apply), and each one is written to the activity log."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Response, status

from src.activity_logs.infrastructure.recorder import record
from src.clusters.application import browse, operations
from src.clusters.application.clusters import found
from src.clusters.application.dto import (
    LABEL,
    AddonOut,
    ApplyIn,
    ApplyOut,
    ClusterInfo,
    HelmRelease,
    LogsOut,
    ResourceList,
    ScaleIn,
    UsageOut,
)
from src.clusters.infrastructure.account_clusters import connect
from src.clusters.infrastructure.http.routes import (
    EVERYWHERE,
    ClusterRef,
    Namespace,
    ObjectName,
    Reader,
    repo_of,
)
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires

router = APIRouter(
    prefix="/workspaces/{ws}/clusters/{cluster_id}",
    tags=["Clusters"],
    responses=error_responses(401, 403, 404, 422, 503),
)
# Logs and changes act with the account's token, whatever its rights: they also need
# the right to use the workspace's cloud accounts, as running a job with them does.
USES_ACCOUNT = requires("cloud-accounts:use")
Operator = Annotated[WorkspaceContext, requires("clusters:operate")]
Applier = Annotated[WorkspaceContext, requires("clusters:apply")]
InNamespace = Annotated[
    str | None, Query(pattern=LABEL, max_length=63, description="only this namespace")
]
Selector = Annotated[
    str | None,
    Query(pattern=r"^[A-Za-z0-9._/=!,() -]{1,300}$", description="Kubernetes label selector"),
]
KindKey = Annotated[str, Path(pattern=r"^[a-z]{1,40}$", description="resource kind, plural")]


def _api(db, context: WorkspaceContext, cluster_id: str):
    row = found(repo_of(db, context), cluster_id)
    return row.name, connect(row)


@router.get("/info", operation_id="get_cluster_info", summary="Version, nodes, namespaces")
def get_cluster_info(cluster_id: ClusterRef, context: Reader, db: DbSession) -> ClusterInfo:
    with _api(db, context, cluster_id)[1] as api:
        return browse.cluster_info(api)


@router.get(
    "/resources/{kind}",
    operation_id="list_cluster_resources",
    summary="Objects of one kind (see the catalogue); secrets show key names only",
)
def list_cluster_resources(
    cluster_id: ClusterRef,
    kind: KindKey,
    context: Reader,
    db: DbSession,
    namespace: InNamespace = None,
    selector: Selector = None,
) -> ResourceList:
    with _api(db, context, cluster_id)[1] as api:
        return browse.list_kind(api, kind, namespace, selector)


@router.get(
    "/namespaces/{namespace}/pods/{pod}/logs",
    operation_id="get_pod_logs",
    dependencies=[USES_ACCOUNT],
    summary="The last lines of a pod's log",
)
def get_pod_logs(
    cluster_id: ClusterRef,
    namespace: Namespace,
    pod: ObjectName,
    context: Reader,
    db: DbSession,
    container: Annotated[
        str | None, Query(pattern=LABEL, max_length=63, description="needed if the pod has several")
    ] = None,
    previous: Annotated[bool, Query(description="logs of the previous, crashed container")] = False,
) -> LogsOut:
    with _api(db, context, cluster_id)[1] as api:
        return browse.pod_logs(api, namespace, pod, container, previous)


@router.get("/usage", operation_id="get_cluster_usage", summary="CPU and memory now")
def get_cluster_usage(
    cluster_id: ClusterRef, context: Reader, db: DbSession, namespace: InNamespace = None
) -> UsageOut:
    with _api(db, context, cluster_id)[1] as api:
        return browse.usage(api, namespace)


@router.get("/addons", operation_id="list_cluster_addons", summary="Add-ons it runs")
def list_cluster_addons(cluster_id: ClusterRef, context: Reader, db: DbSession) -> list[AddonOut]:
    with _api(db, context, cluster_id)[1] as api:
        return browse.addons(api)


@router.get("/helm-releases", operation_id="list_helm_releases", summary="Helm releases")
def list_helm_releases(
    cluster_id: ClusterRef, context: Reader, db: DbSession, namespace: InNamespace = None
) -> list[HelmRelease]:
    with _api(db, context, cluster_id)[1] as api:
        return browse.helm_releases(api, namespace)


@router.post(
    "/namespaces/{namespace}/{kind}/{name}/scale",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="scale_workload",
    dependencies=[USES_ACCOUNT],
    summary="Set a deployment's or stateful set's replicas",
)
def scale_workload(
    cluster_id: ClusterRef,
    namespace: Namespace,
    kind: KindKey,
    name: ObjectName,
    data: ScaleIn,
    context: Operator,
    db: DbSession,
) -> Response:
    cluster, api = _api(db, context, cluster_id)
    with api:
        operations.scale(api, kind, namespace, name, data.replicas)
    record(
        db, context, EVERYWHERE, f"Scale {kind} {namespace}/{name} to {data.replicas} on {cluster}"
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/namespaces/{namespace}/{kind}/{name}/restart",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="restart_workload",
    dependencies=[USES_ACCOUNT],
    summary="Roll a deployment's or stateful set's pods",
)
def restart_workload(
    cluster_id: ClusterRef,
    namespace: Namespace,
    kind: KindKey,
    name: ObjectName,
    context: Operator,
    db: DbSession,
) -> Response:
    cluster, api = _api(db, context, cluster_id)
    with api:
        operations.restart(api, kind, namespace, name)
    record(db, context, EVERYWHERE, f"Restart {kind} {namespace}/{name} on {cluster}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/namespaces/{namespace}/pods/{pod}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_pod",
    dependencies=[USES_ACCOUNT],
    summary="Delete a pod; its controller replaces it",
)
def delete_pod(
    cluster_id: ClusterRef, namespace: Namespace, pod: ObjectName, context: Operator, db: DbSession
) -> Response:
    cluster, api = _api(db, context, cluster_id)
    with api:
        operations.delete_pod(api, namespace, pod)
    record(db, context, EVERYWHERE, f"Delete pod {namespace}/{pod} on {cluster}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/apply",
    operation_id="apply_manifest",
    dependencies=[USES_ACCOUNT],
    summary="Server-side apply YAML; a dry run (the default) changes nothing",
)
def apply_manifest(
    cluster_id: ClusterRef, data: ApplyIn, context: Applier, db: DbSession
) -> ApplyOut:
    cluster, api = _api(db, context, cluster_id)
    with api:
        applied = operations.apply_manifest(api, data.manifest, data.dry_run)
    if not data.dry_run:
        names = ", ".join(f"{o.kind}/{o.name}" for o in applied.objects)[:400]
        record(db, context, EVERYWHERE, f"Apply {names} on {cluster}")
    return applied
