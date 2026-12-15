# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The cluster a Kubernetes account names, as a kubeconfig SLD writes itself.

- The API server must resolve to public addresses only, unless the operator lists it
  in SLD_KUBE_API_ALLOWLIST; it is resolved once here and the kubeconfig names that
  address, with `tls-server-name` keeping the certificate checked against the host.
- The CA is the account's own (certificate-authority-data); the token is decrypted
  into the 0600 kubeconfig. No exec or auth-provider plugin can be in it: SLD writes
  every field, the account never supplies a kubeconfig.
"""

import base64
import ipaddress
import json
import os
import socket
from pathlib import Path
from urllib.parse import urlsplit

from src.worker.security.providers_credentials import decrypt
from src.worker.security.workspace_files import write_inside

ALLOWLIST_ENV = "SLD_KUBE_API_ALLOWLIST"
KUBECONFIG_FILE = ".sld-kubeconfig"
PEM = "-----BEGIN CERTIFICATE-----"


class KubeRefused(ValueError):
    """The account cannot be used; the message is a fixed reason code."""


def public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])
    return ip.is_global and not (ip.is_multicast or ip.is_reserved)


# Read once, at import: during a run os.environ also holds the tenant's variables.
OPERATOR_ALLOWLIST = frozenset(
    e.strip().lower() for e in os.getenv(ALLOWLIST_ENV, "").split(",") if e.strip()
)


def _server(secreto: dict) -> tuple[str, int]:
    parts = urlsplit(str(secreto.get("server") or ""))
    try:
        port = parts.port or 443
    except ValueError:
        raise KubeRefused("settings_invalid") from None
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.username
        or parts.path not in ("", "/")
    ):
        raise KubeRefused("settings_invalid")
    return parts.hostname.lower(), port


def checked_address(host: str, port: int) -> str:
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except OSError:
        raise KubeRefused("host_unresolvable") from None
    addresses = [info[4][0] for info in infos]
    listed = host in OPERATOR_ALLOWLIST or f"{host}:{port}" in OPERATOR_ALLOWLIST
    if not addresses or not (listed or all(map(public, addresses))):
        raise KubeRefused("host_not_allowed")
    return addresses[0]


def kubeconfig(secreto: dict, address: str, host: str, port: int) -> dict:
    ca = str(secreto.get("ca_cert") or "")
    if not ca.lstrip().startswith(PEM) or not secreto.get("token"):
        raise KubeRefused("settings_invalid")
    shown = f"[{address}]" if ":" in address else address
    cluster = {
        "server": f"https://{shown}:{port}",
        "tls-server-name": host,
        "certificate-authority-data": base64.b64encode(ca.encode()).decode(),
    }
    return {
        "apiVersion": "v1",
        "kind": "Config",
        "clusters": [{"name": "sld", "cluster": cluster}],
        "users": [{"name": "sld", "user": {"token": decrypt(secreto["token"])}}],
        "contexts": [{"name": "sld", "context": {"cluster": "sld", "user": "sld"}}],
        "current-context": "sld",
    }


def materialise(secreto: dict, folder: Path) -> dict[str, str]:
    """Write the kubeconfig into the run dir; the environment that points at it."""
    host, port = _server(secreto)
    config = kubeconfig(secreto, checked_address(host, port), host, port)
    target = folder / KUBECONFIG_FILE
    write_inside(folder, target, json.dumps(config))  # JSON is YAML
    return {"KUBECONFIG": str(target)}
