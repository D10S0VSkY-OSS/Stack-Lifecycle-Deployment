# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""One network per job: internal, no IPv4 on the host's bridge, and only the
egress proxy attached (as `sld-egress`). Jobs never share a network, so one
tenant's job cannot reach another's; and the host's ports stay out of reach."""

import subprocess
from collections.abc import Iterator
from contextlib import contextmanager

PROXY_ALIAS = "sld-egress"


def _docker(docker: str, *args: str, check: bool = True) -> None:
    subprocess.run([docker, *args], check=check, capture_output=True)


def create_argv(docker: str, network: str) -> list[str]:
    return [
        docker, "network", "create", "--internal",
        "-o", "com.docker.network.bridge.inhibit_ipv4=true",
        "--label", "sld.job-network=1", network,
    ]  # fmt: skip


@contextmanager
def job_network(docker: str, network: str, proxy_container: str) -> Iterator[str]:
    subprocess.run(create_argv(docker, network), check=True, capture_output=True)
    try:
        if proxy_container:
            _docker(docker, "network", "connect", "--alias", PROXY_ALIAS, network, proxy_container)
        yield network
    finally:
        if proxy_container:
            _docker(docker, "network", "disconnect", "-f", network, proxy_container, check=False)
        _docker(docker, "network", "rm", network, check=False)
