# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Outbound calls to an integration's base URL without SSRF.

The URL must be https and its host must resolve only to public addresses (no
private, loopback, link-local, metadata or reserved ones). The request then goes to
the address that was checked, with TLS still verified against the host name, so a
second DNS answer cannot point it elsewhere; redirects and proxies are not followed.
"""

import ipaddress
import socket
from collections.abc import Callable
from urllib.parse import urlsplit, urlunsplit

import requests
from requests.adapters import HTTPAdapter


class UnsafeEndpoint(ValueError):
    """The base URL is not a public https endpoint."""


def _nobody(_host: str, _port: int) -> bool:
    return False


def _public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    return ip.is_global and not (ip.is_multicast or ip.is_reserved)


def public_address(host: str, port: int, trusted: bool = False) -> str:
    """The first address of host, once every address it resolves to is public; any
    address when the operator listed the host (trusted)."""
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except OSError:
        raise UnsafeEndpoint("the host does not resolve") from None
    addresses = [info[4][0] for info in infos]
    if not addresses or not (trusted or all(_public(a) for a in addresses)):
        raise UnsafeEndpoint("the host resolves to a non-public address")
    return addresses[0]


def checked_url(url: str, trusted: Callable[[str, int], bool] = _nobody) -> tuple[str, str, int]:
    """(host, public address, port) of an https URL, or UnsafeEndpoint; a host the
    operator trusts may resolve to a private address."""
    parts = urlsplit(url or "")
    host = (parts.hostname or "").lower().rstrip(".")
    if parts.scheme != "https" or not host or parts.username or parts.password:
        raise UnsafeEndpoint("the base URL must be https://host")
    try:
        port = parts.port or 443
    except ValueError:
        raise UnsafeEndpoint("the base URL has a bad port") from None
    return host, public_address(host, port, trusted(host, port)), port


def check_base_url(base_url: str | None) -> None:
    """For writes: a stored base URL is public https, as the probe will need it."""
    if base_url:
        checked_url(base_url)


class _ServerName(HTTPAdapter):
    """TLS to a pinned address, SNI and certificate checked against the host name."""

    def __init__(self, host: str) -> None:
        self._host = host
        super().__init__()

    def init_poolmanager(self, *args, **kwargs):
        kwargs["server_hostname"] = self._host
        kwargs["assert_hostname"] = self._host
        super().init_poolmanager(*args, **kwargs)


class PinnedSession(requests.Session):
    """Every request goes to the checked address of one host, nowhere else."""

    def __init__(self, base_url: str, trusted: Callable[[str, int], bool] = _nobody) -> None:
        super().__init__()
        self._host, address, self._port = checked_url(base_url, trusted)
        self._netloc = f"[{address}]" if ":" in address else address
        self.trust_env = False  # no proxy from the environment
        self.mount("https://", _ServerName(self._host))
        self.mount("http://", _Refused())

    def request(self, method, url, **kwargs):
        parts = urlsplit(url)
        if parts.scheme != "https" or (parts.hostname or "").lower() != self._host:
            raise UnsafeEndpoint("a pinned session only calls its own host")
        kwargs.pop("allow_redirects", None)  # a redirect could leave the checked host
        headers = dict(kwargs.pop("headers", None) or {})
        headers["Host"] = self._host if self._port == 443 else f"{self._host}:{self._port}"
        pinned = urlunsplit(parts._replace(netloc=f"{self._netloc}:{self._port}"))
        return super().request(method, pinned, headers=headers, allow_redirects=False, **kwargs)


class _Refused(HTTPAdapter):
    def send(self, *args, **kwargs):
        raise UnsafeEndpoint("plain http is refused")
