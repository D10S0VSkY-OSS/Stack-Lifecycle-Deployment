# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A workspace's clusters: its Kubernetes accounts, added and changed in Providers."""

from src.clusters.application.dto import ClusterOut
from src.shared_kernel.domain.errors import NotFoundError


def found(repo, ref: str):
    row = repo.find(ref)
    if row is None:
        raise NotFoundError("cluster not found")
    return row


def list_clusters(repo) -> list[ClusterOut]:
    return [ClusterOut.of(r) for r in repo.all()]
