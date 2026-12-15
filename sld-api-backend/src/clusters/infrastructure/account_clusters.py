# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A workspace's clusters are its Kubernetes accounts (Providers): one registration
serves browsing here and the helm and kustomize engines."""

from src.cloud_accounts.domain.providers import KUBE
from src.cloud_accounts.infrastructure.models import CloudAccountRow
from src.cloud_accounts.infrastructure.sealing import unseal
from src.cloud_accounts.infrastructure.sql_accounts import SqlCloudAccounts
from src.clusters.infrastructure.kube_api import KubeApi
from src.shared_kernel.domain.errors import ValidationFailedError


class AccountClusters:
    def __init__(self, db, workspace_id) -> None:
        self._accounts = SqlCloudAccounts(db, workspace_id)

    def all(self) -> list[CloudAccountRow]:
        return [row for row in self._accounts.every() if row.provider == KUBE][:200]

    def find(self, ref: str) -> CloudAccountRow | None:
        row = self._accounts.find(ref)
        return row if row is not None and row.provider == KUBE else None


def secrets_of(row: CloudAccountRow) -> tuple[str, str, str]:
    """(server, CA, token) of a Kubernetes account."""
    token = unseal(row.sealed_secret)[0].get("token")
    if not token:
        raise ValidationFailedError("the account has no token", "CLUSTER_TOKEN_REQUIRED")
    return row.settings["server"], row.settings["ca_cert"], token


def connect(row: CloudAccountRow) -> KubeApi:
    return KubeApi(*secrets_of(row))
