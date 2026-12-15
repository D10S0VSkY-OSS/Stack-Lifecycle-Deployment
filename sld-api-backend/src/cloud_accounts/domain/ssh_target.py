# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A server reached over SSH (a VPS): where it is, who logs in and the host key it
must show. Every field ends up on an ssh command line or in a known_hosts file, so
each one is checked against a strict shape here, before it is stored.

The host key is pinned, never learnt: a known_hosts line or a public key is kept as
"<type> <base64>", a fingerprint as "SHA256:<base64>". Markers (@cert-authority,
@revoked), several lines or a blob that names another key type are refused.
"""

import base64
import binascii
import ipaddress
import re

from src.shared_kernel.domain.errors import ValidationFailedError

DEFAULT_PORT = 22
KEY_TYPES = frozenset(
    {
        "ssh-ed25519",
        "ecdsa-sha2-nistp256",
        "ecdsa-sha2-nistp384",
        "ecdsa-sha2-nistp521",
        "ssh-rsa",
    }
)
# fullmatch everywhere: `$` would let a trailing newline through.
FINGERPRINT = re.compile(r"SHA256:[A-Za-z0-9+/]{43}")
LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
HOSTNAME = re.compile(rf"(?=.{{1,253}}\Z){LABEL}(?:\.{LABEL})*")
USER = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,31}")  # never starts with "-"
PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
MAX_KEY_TEXT = 16 * 1024


def _invalid(why: str) -> ValidationFailedError:
    return ValidationFailedError(why, "SETTINGS_INVALID")


def _host(value) -> str:
    host = str(value or "").strip().lower().rstrip(".")
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        pass
    if not HOSTNAME.fullmatch(host):
        raise _invalid("host must be a host name or an IP address")
    return host


def _port(value) -> str:
    text = str(value or DEFAULT_PORT).strip()
    if not (text.isascii() and text.isdigit()) or not 0 < int(text) < 65536:
        raise _invalid("port must be a number from 1 to 65535")
    return str(int(text))


def _user(value) -> str:
    user = str(value or "").strip()
    if not USER.fullmatch(user):
        raise _invalid("user must be a plain login name")
    return user


def _blob_type(encoded: str) -> str:
    """The key type a public key blob names first (an RFC 4253 string)."""
    try:
        blob = base64.b64decode(encoded, validate=True)
    except binascii.Error, ValueError:
        raise _invalid("the host key is not base64") from None
    size = int.from_bytes(blob[:4], "big")
    return blob[4 : 4 + size].decode("ascii", "replace") if len(blob) > 4 + size else ""


def pinned_host_key(value) -> str:
    """'<type> <base64>' from a known_hosts line or a public key, or a fingerprint."""
    text = str(value or "").strip()
    if FINGERPRINT.fullmatch(text):
        return text
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) != 1 or len(text) > MAX_KEY_TEXT:
        raise _invalid("the host key must be one known_hosts line, public key or fingerprint")
    fields = lines[0].split()
    if fields and fields[0] not in KEY_TYPES:
        fields = fields[1:]  # a known_hosts line starts with its host names
    if len(fields) < 2 or fields[0] not in KEY_TYPES:
        raise _invalid(f"the host key type must be one of {sorted(KEY_TYPES)}")
    if _blob_type(fields[1]) != fields[0]:
        raise _invalid("the host key does not match its type")
    return f"{fields[0]} {fields[1]}"


def _target_entry(entry: str) -> str:
    """One host a run may move the account to: a host name, an IP or a CIDR block."""
    try:
        return str(ipaddress.ip_network(entry, strict=False))
    except ValueError:
        return _host(entry)


def _targets(value) -> str:
    """Comma-separated hosts or CIDR blocks the account's Ansible runs may move to,
    e.g. the subnet a Terraform deployment's instances get. Empty: none."""
    entries = [e.strip() for e in str(value or "").split(",") if e.strip()]
    if len(entries) > 20:
        raise _invalid("targets holds at most 20 hosts or blocks")
    return ",".join(_target_entry(e) for e in entries)


def vcenter_host(value) -> str:
    """A vCenter is a host name or an IP, like an SSH host: no scheme, path or port."""
    return _host(value)


def checked_target(settings: dict) -> dict:
    """The settings of an SSH account, normalised; SETTINGS_INVALID otherwise."""
    targets = _targets(settings.get("targets"))
    return (
        settings
        | ({"targets": targets} if targets else {})
        | {
            "host": _host(settings.get("host")),
            "port": _port(settings.get("port")),
            "user": _user(settings.get("user")),
            "host_key": pinned_host_key(settings.get("host_key")),
        }
    )


def checked_key(credentials: dict) -> dict:
    """The private key looks like one (the worker parses it); never echoed back."""
    key = credentials.get("private_key")
    if key is not None and (len(key) > MAX_KEY_TEXT or not PRIVATE_KEY.search(key)):
        raise ValidationFailedError("private_key is not a private key", "CREDENTIALS_INVALID")
    return credentials
