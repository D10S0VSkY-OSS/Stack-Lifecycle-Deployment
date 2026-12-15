# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import json
import struct

import pytest

from src.clusters.infrastructure import kube_exec
from src.clusters.infrastructure.http.exec_routes import _argv
from src.shared_kernel.domain.errors import ForbiddenError, ValidationFailedError


class FakeSocket:
    def __init__(self, data: bytes):
        self.data, self.sent = data, b""

    def recv(self, size: int) -> bytes:
        chunk, self.data = self.data[:size], self.data[size:]
        return chunk

    def sendall(self, data: bytes) -> None:
        self.sent += data

    def settimeout(self, seconds: float) -> None:
        pass


def frame(payload: bytes, opcode: int = 0x2) -> bytes:
    size = len(payload)
    head = (
        struct.pack(">BB", 0x80 | opcode, size)
        if size < 126
        else struct.pack(">BBH", 0x80 | opcode, 126, size)
    )
    return head + payload


def status(code: int) -> bytes:
    if code == 0:
        return json.dumps({"status": "Success"}).encode()
    causes = [{"reason": "ExitCode", "message": str(code)}]
    return json.dumps({"status": "Failure", "details": {"causes": causes}}).encode()


def test_the_output_and_the_exit_code_come_back():
    data = (
        frame(b"\x01hello ")
        + frame(b"\x01world\n")
        + frame(b"\x02warn")
        + frame(b"\x03" + status(3))
    )
    result = kube_exec._collect(FakeSocket(data + frame(b"", 0x8)))
    assert (result.stdout, result.stderr, result.exit_code) == ("hello world\n", "warn", 3)
    assert not result.truncated
    ok = kube_exec._collect(FakeSocket(frame(b"\x03" + status(0))))
    assert ok.exit_code == 0


def test_the_output_is_capped(monkeypatch):
    monkeypatch.setattr(kube_exec, "MAX_OUTPUT", 4)
    result = kube_exec._collect(FakeSocket(frame(b"\x01abcdef")))
    assert result.stdout == "abcd" and result.truncated


def test_the_handshake_needs_an_upgrade():
    sock = FakeSocket(b"HTTP/1.1 101 Switching Protocols\r\n\r\n")
    kube_exec._handshake(sock, "k:6443", "/api/v1/x/exec?command=ls", "tok")
    assert b"Sec-WebSocket-Protocol: v4.channel.k8s.io" in sock.sent
    with pytest.raises(ForbiddenError):
        kube_exec._handshake(FakeSocket(b"HTTP/1.1 403 Forbidden\r\n\r\n"), "k", "/", "t")


def test_a_command_is_split_never_given_to_a_shell():
    assert _argv("ls -la '/var/log/my app'") == ["ls", "-la", "/var/log/my app"]
    with pytest.raises(ValidationFailedError):
        _argv("echo 'open")


def test_frames_read_with_the_handshake_are_kept():
    first = frame(b"\x01early")
    sock = kube_exec._Stream(FakeSocket(b"HTTP/1.1 101 OK\r\n\r\n" + first), deadline=1e12)
    sock.buffered = kube_exec._handshake(sock, "k", "/", "t")
    assert kube_exec._collect(sock).stdout == "early"


def test_the_deadline_bounds_the_whole_exec():
    sock = kube_exec._Stream(FakeSocket(frame(b"\x01late")), deadline=0)
    assert kube_exec._collect(sock).stdout == ""


def test_a_command_that_cannot_start_says_why():
    failure = json.dumps({"status": "Failure", "message": "exec: echo: not found"}).encode()
    result = kube_exec._collect(FakeSocket(frame(b"\x03" + failure)))
    assert result.exit_code is None and "not found" in result.stderr
