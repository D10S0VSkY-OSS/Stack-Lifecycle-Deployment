# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Run one command in a pod's container and read what it prints (no terminal, no stdin).

Kubernetes serves exec only over a WebSocket (`v4.channel.k8s.io`): each binary frame
starts with its channel, 1 stdout, 2 stderr, 3 the final status. The connection goes
to the address the cluster's server was checked to, TLS verified against the
cluster's CA and host name, as every other call (kube_api). Output, frames and time
are bounded.
"""

import base64
import json
import os
import socket
import ssl
import struct
import time
from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit

from src.clusters.infrastructure.kube_api import trusted
from src.integrations.infrastructure.safe_http import UnsafeEndpoint, checked_url
from src.shared_kernel.domain.errors import (
    ForbiddenError,
    UnavailableError,
    ValidationFailedError,
)

PROTOCOL = "v4.channel.k8s.io"
SECONDS = 20
MAX_OUTPUT = 256 * 1024
MAX_FRAME = 1024 * 1024
MAX_STATUS = 16 * 1024
HEAD_LIMIT = 16 * 1024
STDOUT, STDERR, STATUS = 1, 2, 3
CLOSE, PING = 0x8, 0x9


@dataclass
class ExecResult:
    stdout: str
    stderr: str
    exit_code: int | None
    truncated: bool


def _connect(server: str, ca_cert: str) -> tuple[ssl.SSLSocket, str]:
    try:
        host, address, port = checked_url(server, trusted)
    except UnsafeEndpoint as err:
        raise ValidationFailedError(
            f"the cluster is not allowed: {err}", "CLUSTER_NOT_ALLOWED"
        ) from None
    context = ssl.create_default_context(cadata=ca_cert)
    try:
        raw = socket.create_connection((address, port), timeout=5)
        tls = context.wrap_socket(raw, server_hostname=host)
    except ssl.SSLError:
        raise UnavailableError(
            "the cluster's certificate does not match its CA", "CLUSTER_TLS"
        ) from None
    except OSError:
        raise UnavailableError("the cluster did not answer", "CLUSTER_UNREACHABLE") from None
    tls.settimeout(SECONDS)
    return tls, host if port == 443 else f"{host}:{port}"


class _Stream:
    """The socket with one deadline for the whole exec, and the bytes the handshake
    read past the header kept for the first frames."""

    def __init__(self, sock, deadline: float, buffered: bytes = b"") -> None:
        self.sock, self.deadline, self.buffered = sock, deadline, buffered

    def sendall(self, data: bytes) -> None:
        self.sock.sendall(data)

    def recv(self, size: int) -> bytes:
        if self.buffered:
            chunk, self.buffered = self.buffered[:size], self.buffered[size:]
            return chunk
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError
        self.sock.settimeout(left)
        return self.sock.recv(size)


def _read_exact(sock, size: int) -> bytes:
    data = b""
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise EOFError
        data += chunk
    return data


def _handshake(sock, host: str, path: str, token: str) -> bytes:
    """Upgrades the connection; returns what was read past the response's head."""
    key = base64.b64encode(os.urandom(16)).decode()
    request = (
        f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\n"
        f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
        f"Sec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: {PROTOCOL}\r\n"
        f"Authorization: Bearer {token}\r\n\r\n"
    )
    sock.sendall(request.encode())
    head = b""
    while b"\r\n\r\n" not in head:
        chunk = sock.recv(1024)
        if not chunk or len(head) > HEAD_LIMIT:
            raise UnavailableError("the cluster closed the exec", "CLUSTER_ERROR")
        head += chunk
    head, rest = head.split(b"\r\n\r\n", 1)
    status = head.split(b"\r\n", 1)[0].split()
    code = int(status[1]) if len(status) > 1 and status[1].isdigit() else 0
    if code == 101:
        return rest
    if code in (401, 403):
        raise ForbiddenError("the token may not exec in this pod", "CLUSTER_FORBIDDEN")
    raise ValidationFailedError(f"the cluster refused the exec ({code})", "CLUSTER_REFUSED")


def _frame(sock) -> tuple[int, bytes]:
    first, second = _read_exact(sock, 2)
    size = second & 0x7F
    if size == 126:
        size = struct.unpack(">H", _read_exact(sock, 2))[0]
    elif size == 127:
        size = struct.unpack(">Q", _read_exact(sock, 8))[0]
    if size > MAX_FRAME:
        raise UnavailableError("the cluster's answer is too large", "CLUSTER_TOO_LARGE")
    mask = _read_exact(sock, 4) if second & 0x80 else b""
    payload = _read_exact(sock, size)
    if mask:
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return first & 0x0F, payload


def _ending(status: bytes) -> tuple[int | None, str]:
    """(exit code, why it failed) from the status channel; a command that could not
    start (not in the image) has no exit code, only the cluster's message."""
    try:
        found = json.loads(status or b"{}")
    except ValueError:
        return None, ""
    if found.get("status") == "Success":
        return 0, ""
    causes = (found.get("details") or {}).get("causes") or []
    code = next((c.get("message") for c in causes if c.get("reason") == "ExitCode"), None)
    if str(code or "").isdigit():
        return int(code), ""
    return None, str(found.get("message") or "")[:1000]


def _collect(sock) -> ExecResult:
    out = {STDOUT: b"", STDERR: b""}
    status, truncated = b"", False
    while True:
        try:
            opcode, payload = _frame(sock)
        except EOFError, TimeoutError:
            break
        if opcode == CLOSE:
            break
        if opcode == PING or not payload:
            continue
        channel, data = payload[0], payload[1:]
        if channel == STATUS:
            status = (status + data)[:MAX_STATUS]
        elif channel in out:
            room = MAX_OUTPUT - len(out[STDOUT]) - len(out[STDERR])
            truncated = truncated or len(data) > room
            out[channel] += data[: max(room, 0)]
    text = {k: v.decode(errors="replace") for k, v in out.items()}
    code, failure = _ending(status)
    stderr = f"{text[STDERR]}{failure}\n" if failure else text[STDERR]
    return ExecResult(text[STDOUT], stderr, code, truncated)


def exec_in_pod(
    server: str, ca_cert: str, token: str, where: tuple[str, str, str | None], argv: list[str]
) -> ExecResult:
    """argv run in the pod (namespace, pod, container); its output once it ends or times out."""
    namespace, pod, container = where
    query = [("command", arg) for arg in argv] + [("stdout", "true"), ("stderr", "true")]
    query += [("container", container)] if container else []
    path = f"/api/v1/namespaces/{namespace}/pods/{pod}/exec?{urlencode(query)}"
    sock, host = _connect(server, ca_cert)
    stream = _Stream(sock, time.monotonic() + SECONDS)
    try:
        stream.buffered = _handshake(
            stream, host, f"{urlsplit(server).path.rstrip('/')}{path}", token
        )
        return _collect(stream)
    finally:
        sock.close()
