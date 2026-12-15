# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""An SSH account's host must be public, as an integration's base URL must (no
private, loopback, link-local or metadata address), unless the operator lists it in
SLD_SSH_HOST_ALLOWLIST. The worker checks again, and connects to the address it
checked, when it runs: a DNS answer can change after the account is saved."""

from urllib.parse import urlsplit

from config.api import settings as config
from src.integrations.infrastructure.safe_http import UnsafeEndpoint, public_address
from src.shared_kernel.domain.errors import ValidationFailedError


def operator_allowed(host: str, port: str) -> bool:
    listed = set(config.SSH_HOST_ALLOWLIST)
    return host in listed or f"{host}:{port}" in listed


def check_cluster_host(settings: dict) -> None:
    """A Kubernetes account's API server: public, or listed in SLD_KUBE_API_ALLOWLIST."""
    from src.clusters.infrastructure.kube_api import trusted

    parts = urlsplit(settings["server"])
    host, port = parts.hostname or "", parts.port or 443
    try:
        public_address(host, port, trusted(host, port))
    except UnsafeEndpoint as err:
        raise ValidationFailedError(
            f"the cluster is not allowed: {err}", "CLUSTER_NOT_ALLOWED"
        ) from None


def check_vcenter_host(settings: dict) -> None:
    """A vSphere account's vCenter: public, or listed in SLD_VSPHERE_HOST_ALLOWLIST, so
    its password goes only to a host the operator knows when the address is private."""
    host = settings["vcenter"]
    if host in config.VSPHERE_HOST_ALLOWLIST:
        return
    try:
        public_address(host, 443)
    except UnsafeEndpoint as err:
        raise ValidationFailedError(
            f"the vCenter is not allowed: {err}", "VCENTER_NOT_ALLOWED"
        ) from None


def check_host(settings: dict) -> None:
    host, port = settings["host"], settings["port"]
    if operator_allowed(host, port):
        return
    try:
        public_address(host, int(port))
    except UnsafeEndpoint as err:
        raise ValidationFailedError(
            f"the SSH host is not allowed: {err}", "SSH_HOST_NOT_ALLOWED"
        ) from None
