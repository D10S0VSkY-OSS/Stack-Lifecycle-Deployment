# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The server an SSH (VPS) account names, made safe to connect to.

- The host must resolve to public addresses only, unless the operator lists it in
  SLD_SSH_HOST_ALLOWLIST; it is resolved once here and the run connects to that
  address (SLD_SSH_HOST), so a later DNS answer cannot move it.
- The host key is pinned: known_hosts holds that one key, under that address. A
  fingerprint pin is matched against the keys the address shows (ssh-keyscan); no
  match, no run. Nothing is ever learnt (StrictHostKeyChecking=yes).
- The private key is decrypted, its passphrase removed, into a 0600 file.
The payload is checked again here: the worker never trusts it to be well formed.
"""

import base64
import hashlib
import ipaddress
import os
import re
import socket
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import serialization

from src.worker.security.providers_credentials import decrypt
from src.worker.security.workspace_files import write_inside

ALLOWLIST_ENV = "SLD_SSH_HOST_ALLOWLIST"
KEY_FILE, KNOWN_HOSTS = ".sld-ssh-key", ".sld-ssh-known-hosts"
SCAN_SECONDS = 5
# fullmatch everywhere: `$` would let a trailing newline through.
HOST = re.compile(r"[A-Za-z0-9][A-Za-z0-9.:-]{0,252}")
USER = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,31}")
KEY = re.compile(r"(ssh-ed25519|ecdsa-sha2-nistp(256|384|521)|ssh-rsa) [A-Za-z0-9+/]+={0,2}")
FINGERPRINT = re.compile(r"SHA256:[A-Za-z0-9+/]{43}")
# Git runs this through the shell: the paths are read from the environment, so the
# same value works where a job container puts the files elsewhere.
GIT_SSH_COMMAND = (
    'ssh -F /dev/null -i "$SLD_SSH_KEY_FILE" -o IdentitiesOnly=yes -o BatchMode=yes'
    ' -o UserKnownHostsFile="$SLD_SSH_KNOWN_HOSTS" -o GlobalKnownHostsFile=/dev/null'
    " -o StrictHostKeyChecking=yes"
)


class SshRefused(ValueError):
    """The account cannot be used; the message is a fixed reason code."""


@dataclass(frozen=True)
class Target:
    address: str
    port: int
    user: str
    host_key: str  # "<type> <base64>"


def _public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])
    return ip.is_global and not (ip.is_multicast or ip.is_reserved)


def _operator_allowlist() -> frozenset[str]:
    return frozenset(e.strip().lower() for e in os.getenv(ALLOWLIST_ENV, "").split(",")) - {""}


# Read once, at import: during a run os.environ also holds the tenant's variables.
OPERATOR_ALLOWLIST = _operator_allowlist()


def _allowlisted(host: str, port: int) -> bool:
    return host in OPERATOR_ALLOWLIST or f"{host}:{port}" in OPERATOR_ALLOWLIST


def checked_address(host: str, port: int) -> str:
    """The address to connect to: every one the host resolves to is public, or the
    operator listed the host."""
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except OSError:
        raise SshRefused("host_unresolvable") from None
    addresses = [info[4][0] for info in infos]
    if not addresses or not (_allowlisted(host, port) or all(map(_public, addresses))):
        raise SshRefused("host_not_allowed")
    return addresses[0]


def fingerprint(key: str) -> str:
    digest = hashlib.sha256(base64.b64decode(key.split()[1])).digest()
    return "SHA256:" + base64.b64encode(digest).decode().rstrip("=")


def keyscan(address: str, port: int) -> list[str]:
    argv = ["ssh-keyscan", "-T", str(SCAN_SECONDS), "-p", str(port), "--", address]
    done = subprocess.run(argv, capture_output=True, text=True, timeout=SCAN_SECONDS * 4)
    keys = [" ".join(line.split()[1:3]) for line in done.stdout.splitlines()]
    return [key for key in keys if KEY.fullmatch(key)]


def pinned_key(pin: str, address: str, port: int, scan: Callable = keyscan) -> str:
    if KEY.fullmatch(pin):
        return pin
    if not FINGERPRINT.fullmatch(pin):
        raise SshRefused("host_key_invalid")
    found = [key for key in scan(address, port) if fingerprint(key) == pin]
    if not found:
        raise SshRefused("host_key_mismatch")
    return found[0]


def target_of(secreto: dict, scan: Callable = keyscan) -> Target:
    host, user = str(secreto.get("host") or ""), str(secreto.get("user") or "")
    port = str(secreto.get("port") or "22")
    valid = HOST.fullmatch(host) and USER.fullmatch(user)
    if not valid or not (port.isascii() and port.isdigit()):
        raise SshRefused("settings_invalid")
    address = checked_address(host.lower(), int(port))
    pin = str(secreto.get("host_key") or "")
    return Target(address, int(port), user, pinned_key(pin, address, int(port), scan))


def private_key_text(secreto: dict) -> str:
    """The key in OpenSSH format with no passphrase, whatever it came as."""
    data = decrypt(secreto["private_key"]).strip().encode() + b"\n"
    password = decrypt(secreto["passphrase"]).encode() if secreto.get("passphrase") else None
    load = (
        serialization.load_ssh_private_key
        if b"OPENSSH PRIVATE KEY" in data
        else serialization.load_pem_private_key
    )
    try:
        key = load(data, password=password)
    except ValueError, TypeError:
        raise SshRefused("private_key_invalid") from None
    plain = serialization.NoEncryption()
    encoding, form = serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH
    return key.private_bytes(encoding, form, plain).decode()


def known_host(target: Target) -> str:
    """How ssh looks the server up: the bare address on port 22, [address]:port else."""
    return target.address if target.port == 22 else f"[{target.address}]:{target.port}"


# Variables that move an Ansible run of an SSH account to another host, e.g. from a
# Terraform deployment's outputs (${deployments.<id>.outputs.host}). The account's key
# and user stay; the host is checked and its key pinned exactly as the account's own.
TARGET_VARIABLES = {"target_host": "host", "target_port": "port", "target_host_key": "host_key"}


def retargeted(secreto: Any, variables: dict | None) -> Any:
    """The SSH account with the host the run's variables name, when they name one."""
    if not isinstance(secreto, dict) or not (variables or {}).get("target_host"):
        return secreto
    if not secreto.get("private_key"):
        return secreto
    moved = {
        key: str(variables[name]) for name, key in TARGET_VARIABLES.items() if name in variables
    }
    if not _listed_target(moved["host"], str(secreto.get("targets") or "")):
        raise SshRefused("target_not_allowed")  # only where the account's admin allows
    if "host_key" not in moved:
        raise SshRefused("host_key_invalid")  # a new host is never trusted on first use
    return {**secreto, "port": "22", **moved}


def _listed_target(host: str, targets: str) -> bool:
    """The host is one of the account's targets, or an IP inside one of its blocks."""
    entries = {e.strip().lower() for e in targets.split(",")} - {""}
    if host.lower() in entries:
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return any(ip in ipaddress.ip_network(e, strict=False) for e in entries if "/" in e)


def materialise(secreto: dict, folder: Path, scan: Callable = keyscan) -> dict[str, str]:
    """Key and known_hosts files in `folder`; the environment every tool reads."""
    target = target_of(secreto, scan)
    key_file, known_hosts = folder / KEY_FILE, folder / KNOWN_HOSTS
    write_inside(folder, key_file, private_key_text(secreto))
    write_inside(folder, known_hosts, f"{known_host(target)} {target.host_key}\n")
    values = {
        "host": target.address,
        "port": str(target.port),
        "user": target.user,
        "host_key": target.host_key,
    }
    env = {f"SLD_SSH_{name.upper()}": value for name, value in values.items()}
    env |= {f"TF_VAR_sld_ssh_{name}": value for name, value in values.items()}
    files = {"SLD_SSH_KEY_FILE": str(key_file), "TF_VAR_sld_ssh_private_key_file": str(key_file)}
    return (
        env | files | {"SLD_SSH_KNOWN_HOSTS": str(known_hosts), "GIT_SSH_COMMAND": GIT_SSH_COMMAND}
    )


def forget(folder: Path) -> None:
    """The run's key and known_hosts files, gone (the run dir goes later as well)."""
    for name in (KEY_FILE, KNOWN_HOSTS):
        (folder / name).unlink(missing_ok=True)
