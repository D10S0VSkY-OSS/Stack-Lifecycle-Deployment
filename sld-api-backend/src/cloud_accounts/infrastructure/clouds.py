# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The clouds as the account use cases reach them: host checks against SSRF, the checks
the API makes itself, and the credentials a job carries."""

from src.cloud_accounts.domain.providers import KUBE, SSH, VSPHERE
from src.cloud_accounts.infrastructure.issuer import RunIssuer
from src.cloud_accounts.infrastructure.kube_check import check_cluster
from src.cloud_accounts.infrastructure.models import CloudAccountRow
from src.cloud_accounts.infrastructure.ssh_host import (
    check_cluster_host,
    check_host,
    check_vcenter_host,
)
from src.cloud_accounts.infrastructure.worker_credentials import payload_of

# Settings that name a host SLD will connect to: checked against SSRF on every write.
HOST_CHECKS = {SSH: check_host, KUBE: check_cluster_host, VSPHERE: check_vcenter_host}
# Providers the API checks itself, right away, instead of the worker.
DIRECT_CHECKS = {KUBE: check_cluster}


class ReachableClouds:
    def __init__(self, issuer: RunIssuer | None) -> None:
        self.keyless = issuer is not None

    def check_destination(self, provider: str, settings: dict) -> None:
        if provider in HOST_CHECKS:
            HOST_CHECKS[provider](settings)

    def check_now(self, account: CloudAccountRow) -> tuple[str, str | None] | None:
        check = DIRECT_CHECKS.get(account.provider)
        return check(account) if check else None

    def job_credentials(self, account: CloudAccountRow) -> object:
        return payload_of(account)
