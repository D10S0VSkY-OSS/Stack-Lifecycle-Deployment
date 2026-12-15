# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A Kubernetes account's check, made by the API itself: the same pinned, CA-verified
call the Kubernetes view makes, to the API server's authenticated discovery."""

from src.cloud_accounts.domain.providers import NO_ACCESS, READY
from src.cloud_accounts.infrastructure.models import CloudAccountRow
from src.cloud_accounts.infrastructure.sealing import unseal
from src.clusters.infrastructure.kube_api import KubeApi
from src.shared_kernel.domain.errors import DomainError


def check_cluster(account: CloudAccountRow) -> tuple[str, str | None]:
    token = unseal(account.sealed_secret)[0].get("token")
    if not token:
        return NO_ACCESS, "CLUSTER_TOKEN_REQUIRED"
    try:
        with KubeApi(account.settings["server"], account.settings["ca_cert"], token) as api:
            api.get("/api")
    except DomainError as err:
        return NO_ACCESS, err.code
    return READY, None
