# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Does an SSH (VPS) account open its server? One harmless `true` over SSH with the
pinned host key, a fast timeout, and every file gone afterwards. The verdict is a
fixed reason code: nothing the server prints reaches the account."""

import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from src.worker.security.ssh_target import KEY_FILE, KNOWN_HOSTS, SshRefused, keyscan, materialise

READY, NO_ACCESS = "ready", "no_access"
CONNECT_SECONDS = 10
# ssh exits 255 for its own errors; its message says which one.
STDERR_REASONS = (
    ("Host key verification failed", "host_key_mismatch"),
    ("REMOTE HOST IDENTIFICATION HAS CHANGED", "host_key_mismatch"),
    ("Permission denied", "access_denied"),
    ("timed out", "unreachable"),
    ("Connection refused", "unreachable"),
    ("No route to host", "unreachable"),
)


def ssh_argv(folder: Path, env: dict[str, str], command: str = "true") -> list[str]:
    return [
        "ssh", "-F", "/dev/null", "-i", str(folder / KEY_FILE),
        "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
        "-o", f"UserKnownHostsFile={folder / KNOWN_HOSTS}",
        "-o", "GlobalKnownHostsFile=/dev/null", "-o", "StrictHostKeyChecking=yes",
        "-o", f"ConnectTimeout={CONNECT_SECONDS}",
        "-p", env["SLD_SSH_PORT"], "-l", env["SLD_SSH_USER"], "--", env["SLD_SSH_HOST"], command,
    ]  # fmt: skip


def _verdict(returncode: int, stderr: str) -> dict:
    if returncode == 0:
        return {"status": READY, "reason": None}
    reason = next((r for text, r in STDERR_REASONS if text in stderr), "connection_failed")
    return {"status": NO_ACCESS, "reason": reason}


def check_ssh(secreto: dict, run: Callable = subprocess.run, scan: Callable = keyscan) -> dict:
    with tempfile.TemporaryDirectory(prefix="sld-ssh-check-") as scratch:
        folder = Path(scratch)
        try:
            env = materialise(secreto, folder, scan)
            done = run(
                ssh_argv(folder, env),
                capture_output=True,
                text=True,
                timeout=CONNECT_SECONDS * 2,
                env={"PATH": "/usr/bin:/bin", "HOME": scratch},
            )
        except SshRefused as refused:
            return {"status": NO_ACCESS, "reason": str(refused)}
        except subprocess.TimeoutExpired:
            return {"status": NO_ACCESS, "reason": "unreachable"}
    return _verdict(done.returncode, done.stderr)
