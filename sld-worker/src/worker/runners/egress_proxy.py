# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The job network's only way out: an HTTP proxy that reaches allowlisted hosts only.

Job containers sit on an internal network with no IPv4 on the host's bridge
(`docker network create --internal -o com.docker.network.bridge.inhibit_ipv4=true`),
so they reach neither the host's ports nor the internet. This proxy is attached to
that network and to an outbound one; jobs get HTTPS_PROXY / HTTP_PROXY pointing
at it. It tunnels CONNECT and forwards plain HTTP, and only to the hosts in
SLD_EGRESS_ALLOW (comma separated):

- `.amazonaws.com`: that domain and any subdomain, ports 443 and 80;
- `registry.terraform.io`: that host only, ports 443 and 80;
- `remote-state:8080`: that host, that port only.

Anything else (an IP literal included, unless listed) answers 403. The proxy
resolves the name itself and connects to the address it checked (no second
lookup to rebind): an address that is not global (private, loopback, link-local,
docker) is refused unless an exact `host:port` rule names it, as remote-state.
"""

import asyncio
import ipaddress
import os
import socket
from dataclasses import dataclass

DEFAULT_PORTS = frozenset({443, 80})
BUFFER = 64 * 1024
HEAD_LIMIT = 16 * 1024


@dataclass(frozen=True)
class Rule:
    host: str  # ".x.com" = the domain and its subdomains
    port: int | None

    @property
    def exact(self) -> bool:
        """`host:port`: the operator named this endpoint, private addresses allowed."""
        return self.port is not None and not self.host.startswith(".")

    def admits(self, host: str, port: int) -> bool:
        ports = DEFAULT_PORTS if self.port is None else {self.port}
        if port not in ports:
            return False
        if self.host.startswith("."):
            return host == self.host[1:] or host.endswith(self.host)
        return host == self.host


def rules_of(text: str) -> tuple[Rule, ...]:
    rules = []
    for entry in (part.strip().lower() for part in text.split(",")):
        if not entry:
            continue
        host, _, port = entry.rpartition(":") if ":" in entry else (entry, "", "")
        rules.append(Rule(host, int(port) if port else None))
    return tuple(rules)


def rule_for(rules: tuple[Rule, ...], host: str, port: int) -> Rule | None:
    """An exact rule wins over a domain one (it may admit a private address)."""
    host = host.lower().rstrip(".")
    found = [rule for rule in rules if rule.admits(host, port)]
    return next((rule for rule in found if rule.exact), found[0] if found else None)


def allowed(rules: tuple[Rule, ...], host: str, port: int) -> bool:
    return rule_for(rules, host, port) is not None


async def resolve(host: str, port: int) -> list[str]:
    infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return [info[4][0] for info in infos]


def pick_address(addresses: list[str], rule: Rule) -> str | None:
    """The first address the rule may reach: a global one, or any for an exact rule."""
    return next((a for a in addresses if rule.exact or ipaddress.ip_address(a).is_global), None)


def target_of(method: str, target: str) -> tuple[str, int]:
    """(host, port) of a CONNECT authority or a plain-HTTP absolute URI."""
    if method == "CONNECT":
        host, _, port = target.rpartition(":")
        return host.strip("[]"), int(port)
    rest = target.split("://", 1)[1] if "://" in target else target
    authority = rest.split("/", 1)[0]
    host, _, port = authority.rpartition(":") if ":" in authority else (authority, "", "")
    return host, int(port) if port else 80


HOP_BY_HOP = (b"connection:", b"proxy-connection:", b"keep-alive:", b"proxy-authorization:")


def origin_head(head: bytes) -> bytes:
    """A plain-HTTP request as the origin expects it: the path only on the request
    line (servers like uvicorn 404 the absolute form), and `Connection: close`, so
    a kept-alive client cannot send a later request down this checked upstream."""
    request_line, _, rest = head.partition(b"\r\n")
    method, target, version = request_line.split(b" ", 2)
    after_scheme = target.split(b"://", 1)[1] if b"://" in target else target
    path = b"/" + after_scheme.split(b"/", 1)[1] if b"/" in after_scheme else b"/"
    headers = [h for h in rest.split(b"\r\n") if h and not h.lower().startswith(HOP_BY_HOP)]
    lines = [b" ".join((method, path, version)), *headers, b"Connection: close"]
    return b"\r\n".join(lines) + b"\r\n\r\n"


async def _pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while chunk := await reader.read(BUFFER):
            writer.write(chunk)
            await writer.drain()
    finally:
        writer.close()


async def _refuse(writer: asyncio.StreamWriter, status: str) -> None:
    writer.write(f"HTTP/1.1 {status}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".encode())
    await writer.drain()
    writer.close()


async def handle(rules, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        head = await reader.readuntil(b"\r\n\r\n")
    except asyncio.IncompleteReadError, asyncio.LimitOverrunError:
        return await _refuse(writer, "400 Bad Request")
    try:
        method, target, _ = head.split(b"\r\n", 1)[0].decode("latin-1").split(" ", 2)
        host, port = target_of(method, target)
    except ValueError:
        return await _refuse(writer, "400 Bad Request")
    rule = rule_for(rules, host, port)
    if rule is None:
        return await _refuse(writer, "403 Forbidden")
    try:
        address = pick_address(await resolve(host, port), rule)
        if address is None:
            return await _refuse(writer, "403 Forbidden")
        upstream_reader, upstream_writer = await asyncio.open_connection(address, port)
    except OSError:
        return await _refuse(writer, "502 Bad Gateway")
    if method == "CONNECT":
        writer.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
    else:
        upstream_writer.write(origin_head(head))
    await asyncio.gather(_pipe(reader, upstream_writer), _pipe(upstream_reader, writer))


async def serve(rules, host: str = "0.0.0.0", port: int = 3128) -> asyncio.Server:  # noqa: S104
    return await asyncio.start_server(
        lambda r, w: handle(rules, r, w), host, port, limit=HEAD_LIMIT
    )


async def main() -> None:
    rules = rules_of(os.getenv("SLD_EGRESS_ALLOW", ""))
    server = await serve(rules, port=int(os.getenv("SLD_EGRESS_PORT", "3128")))
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
