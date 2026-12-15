# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The job network's egress: allowlisted hosts through the proxy, and no host ports."""

import asyncio
import os
import shutil
import socket
import subprocess
import threading
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from src.worker.runners import egress_proxy
from src.worker.runners.egress_proxy import (
    allowed,
    origin_head,
    pick_address,
    rule_for,
    rules_of,
    serve,
    target_of,
)
from src.worker.runners.job_network import create_argv, job_network

RULES = rules_of(".amazonaws.com, registry.terraform.io, remote-state:8080")


@pytest.mark.parametrize(
    ("host", "port", "ok"),
    [
        ("s3.eu-west-1.amazonaws.com", 443, True),
        ("amazonaws.com", 443, True),
        ("evilamazonaws.com", 443, False),
        ("registry.terraform.io", 443, True),
        ("registry.terraform.io", 22, False),
        ("remote-state", 8080, True),
        ("remote-state", 443, False),
        ("api-backend", 8000, False),
        ("172.17.0.1", 5432, False),
    ],
)
def test_only_allowlisted_hosts_and_ports(host, port, ok):
    assert allowed(RULES, host, port) is ok


def test_targets_of_connect_and_plain_http():
    assert target_of("CONNECT", "sts.amazonaws.com:443") == ("sts.amazonaws.com", 443)
    assert target_of("GET", "http://remote-state:8080/terraform_state/x") == ("remote-state", 8080)
    assert target_of("GET", "http://example.com/") == ("example.com", 80)


def test_plain_http_reaches_the_origin_in_origin_form_and_closes():
    head = (
        b"GET http://remote-state:8080/terraform_state/x?a=1 HTTP/1.1\r\nHost: remote-state:8080"
        b"\r\nProxy-Connection: keep-alive\r\nConnection: keep-alive\r\nAuthorization: Basic x\r\n\r\n"
    )
    assert origin_head(head) == (
        b"GET /terraform_state/x?a=1 HTTP/1.1\r\nHost: remote-state:8080\r\n"
        b"Authorization: Basic x\r\nConnection: close\r\n\r\n"
    )
    assert origin_head(b"GET http://example.com HTTP/1.1\r\n\r\n").startswith(b"GET / HTTP/1.1")


def test_a_domain_rule_reaches_global_addresses_only():
    wildcard = rule_for(RULES, "evil.amazonaws.com", 443)
    for private in ("127.0.0.1", "10.0.0.5", "172.17.0.1", "169.254.169.254", "::1"):
        assert pick_address([private], wildcard) is None
    assert pick_address(["10.0.0.5", "52.94.1.1"], wildcard) == "52.94.1.1"
    exact = rule_for(RULES, "remote-state", 8080)  # named by the operator: private is fine
    assert pick_address(["172.20.0.4"], exact) == "172.20.0.4"


def test_a_name_rebound_to_a_private_address_is_refused_and_never_dialled(monkeypatch):
    dialled = []

    async def private(host, port):
        return ["127.0.0.1"]

    async def dial(host, port):
        dialled.append(host)
        raise OSError

    monkeypatch.setattr(egress_proxy, "resolve", private)
    monkeypatch.setattr(egress_proxy.asyncio, "open_connection", dial)

    async def go():
        proxy = await serve(RULES, "127.0.0.1", 0)
        port = proxy.sockets[0].getsockname()[1]
        reader, writer = await _real_open("127.0.0.1", port)
        writer.write(b"CONNECT rebind.amazonaws.com:443 HTTP/1.1\r\n\r\n")
        answer = await reader.read(100)
        proxy.close()
        return answer

    assert asyncio.run(go()).startswith(b"HTTP/1.1 403")
    assert dialled == []


def test_the_proxy_dials_the_address_it_checked(monkeypatch):
    dialled = []

    async def public(host, port):
        return ["52.94.1.1"]

    async def dial(host, port):
        dialled.append(host)
        raise OSError

    monkeypatch.setattr(egress_proxy, "resolve", public)
    monkeypatch.setattr(egress_proxy.asyncio, "open_connection", dial)

    async def go():
        proxy = await serve(RULES, "127.0.0.1", 0)
        port = proxy.sockets[0].getsockname()[1]
        reader, writer = await _real_open("127.0.0.1", port)
        writer.write(b"CONNECT s3.amazonaws.com:443 HTTP/1.1\r\n\r\n")
        await reader.read(100)
        proxy.close()

    asyncio.run(go())
    assert dialled == ["52.94.1.1"]  # no second lookup by name


_real_open = asyncio.open_connection


def test_each_job_network_is_internal_and_host_blind():
    argv = create_argv("docker", "sld-job-1-net")
    assert "--internal" in argv and "com.docker.network.bridge.inhibit_ipv4=true" in argv


async def _ask(port: int, request: bytes) -> bytes:
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(request)
    await writer.drain()
    answer = await reader.read(4096)
    writer.close()
    return answer


def test_the_proxy_tunnels_allowed_hosts_and_refuses_the_rest():
    async def go():
        echo = await asyncio.start_server(_echo, "127.0.0.1", 0)
        echo_port = echo.sockets[0].getsockname()[1]
        proxy = await serve(rules_of(f"127.0.0.1:{echo_port}"), "127.0.0.1", 0)
        port = proxy.sockets[0].getsockname()[1]
        refused = await _ask(port, b"CONNECT 127.0.0.1:5432 HTTP/1.1\r\n\r\n")
        tunnel = await _ask(port, f"CONNECT 127.0.0.1:{echo_port} HTTP/1.1\r\n\r\n".encode())
        proxy.close()
        echo.close()
        return refused, tunnel

    refused, tunnel = asyncio.run(go())
    assert refused.startswith(b"HTTP/1.1 403")
    assert tunnel.startswith(b"HTTP/1.1 200")


async def _echo(reader, writer):
    writer.write(await reader.read(10))
    writer.close()


class _Ok(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        self.send_response(200)
        self.end_headers()

    def log_message(self, *_):
        pass


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("0.0.0.0", 0))  # noqa: S104
        return probe.getsockname()[1]


@pytest.mark.skipif(
    not shutil.which("docker") or not os.getenv("SLD_TEST_JOB_IMAGE"),
    reason="set SLD_TEST_JOB_IMAGE to an image with busybox wget (e.g. golang:1.25-alpine)",
)
def test_a_job_on_the_internal_network_cannot_reach_host_ports():
    """A server on 0.0.0.0 of the host stays out of reach of the job network."""
    port = _free_port()
    server = HTTPServer(("0.0.0.0", port), _Ok)  # noqa: S104
    threading.Thread(target=server.serve_forever, daemon=True).start()
    network = f"sld-jobs-test-{uuid.uuid4().hex[:8]}"
    create = ["docker", "network", "create", "--internal"]
    create += ["-o", "com.docker.network.bridge.inhibit_ipv4=true", network]
    subprocess.run(create, check=True, capture_output=True)
    probe = "; ".join(
        f"wget -q -T 3 -O- http://{target}:{port}/ && echo REACHED {target}"
        for target in ("172.17.0.1", "host.docker.internal", _host_ip())
    )
    try:
        out = subprocess.run(
            ["docker", "run", "--rm", "--network", network, os.environ["SLD_TEST_JOB_IMAGE"],
             "sh", "-c", probe],
            capture_output=True, text=True, timeout=120,
        ).stdout  # fmt: skip
    finally:
        subprocess.run(["docker", "network", "rm", network], capture_output=True)
        server.shutdown()
    assert "REACHED" not in out


@pytest.mark.skipif(
    not shutil.which("docker") or not os.getenv("SLD_TEST_JOB_IMAGE"),
    reason="set SLD_TEST_JOB_IMAGE to an image with busybox nc and wget",
)
def test_two_jobs_cannot_reach_each_other():
    """Each job has its own network: another tenant's job is not on it."""
    image, tag = os.environ["SLD_TEST_JOB_IMAGE"], uuid.uuid4().hex[:8]
    with (
        job_network("docker", f"sld-job-a-{tag}", "") as a,
        job_network("docker", f"sld-job-b-{tag}", "") as b,
    ):
        listen = ["docker", "run", "-d", "--rm", "--name", f"sld-job-a-{tag}", "--network", a]
        subprocess.run([*listen, image, "nc", "-lk", "-p", "8080"], check=True, capture_output=True)
        try:
            ip = subprocess.run(
                ["docker", "inspect", "-f", f"{{{{(index .NetworkSettings.Networks \"{a}\").IPAddress}}}}",
                 f"sld-job-a-{tag}"],
                check=True, capture_output=True, text=True,
            ).stdout.strip()  # fmt: skip
            probe = f"nc -w 3 {ip} 8080 </dev/null && echo REACHED; nc -w 3 sld-job-a-{tag} 8080 </dev/null && echo REACHED"
            out = subprocess.run(
                ["docker", "run", "--rm", "--network", b, image, "sh", "-c", probe],
                capture_output=True, text=True, timeout=120,
            ).stdout  # fmt: skip
        finally:
            subprocess.run(["docker", "rm", "-f", f"sld-job-a-{tag}"], capture_output=True)
    assert ip and "REACHED" not in out


def _host_ip() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(("192.0.2.1", 9))  # no packet is sent: it only picks a route
        return probe.getsockname()[0]
