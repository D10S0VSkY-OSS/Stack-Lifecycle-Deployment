# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The pod console: one command in a container, its output back. It runs with the
account's token, whatever its rights, so it needs what applying any manifest needs."""

import shlex
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter

from src.activity_logs.infrastructure.recorder import record
from src.clusters.application.clusters import found
from src.clusters.application.dto import ExecIn, ExecOut
from src.clusters.infrastructure.account_clusters import secrets_of
from src.clusters.infrastructure.http.routes import (
    EVERYWHERE,
    ClusterRef,
    Namespace,
    ObjectName,
    repo_of,
)
from src.clusters.infrastructure.kube_exec import exec_in_pod
from src.shared_kernel.domain.errors import ValidationFailedError
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires

router = APIRouter(
    prefix="/workspaces/{ws}/clusters/{cluster_id}",
    tags=["Clusters"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Applier = Annotated[WorkspaceContext, requires("clusters:apply")]


def _argv(command: str) -> list[str]:
    try:
        argv = shlex.split(command)
    except ValueError:
        raise ValidationFailedError("the command has an open quote", "COMMAND_INVALID") from None
    if not argv:
        raise ValidationFailedError("the command is empty", "COMMAND_INVALID")
    return argv


@router.post(
    "/namespaces/{namespace}/pods/{pod}/exec",
    operation_id="exec_in_pod",
    summary="Run one command in a pod's container and return its output",
    dependencies=[requires("cloud-accounts:use")],
)
def run_in_pod(
    cluster_id: ClusterRef,
    namespace: Namespace,
    pod: ObjectName,
    data: ExecIn,
    context: Applier,
    db: DbSession,
) -> ExecOut:
    row = found(repo_of(db, context), cluster_id)
    argv = _argv(data.command)
    # Recorded before it runs: a command that hangs or fails is still on the log.
    record(db, context, EVERYWHERE, f"Exec in {namespace}/{pod} on {row.name}: {argv[0]}"[:300])
    server, ca_cert, token = secrets_of(row)
    return ExecOut(
        **asdict(exec_in_pod(server, ca_cert, token, (namespace, pod, data.container), argv))
    )
