# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Download IaC tools once per version into /tmp/<version>/<tool>, checksum verified."""

import fcntl
import hashlib
import io
import logging
import os
import re
import shutil
import stat
import tarfile
import tempfile
import zipfile
from collections.abc import Callable
from pathlib import Path

import requests

from config.api import settings

_TIMEOUT = 120
_SEMVER = re.compile(r"v?\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?")
_GITHUB = "https://github.com"
BIN_ROOT = Path("/tmp")


def checked_version(version: str) -> str:
    """Versions come from users and end up in paths and URLs: allow semver only."""
    if not _SEMVER.fullmatch(version or ""):
        raise ValueError(f"Invalid tool version {version!r}; expected e.g. 1.9.0 or v1.9.0")
    return version.lstrip("v")


def _fetch(url: str) -> bytes:
    """Download bytes over VERIFIED TLS."""
    resp = requests.get(url, timeout=_TIMEOUT)
    resp.raise_for_status()
    return resp.content


def _expected_sum(sums_url: str, filename: str) -> str | None:
    """The expected SHA256 for `filename` from a published SUMS file, or None if the
    SUMS file can't be fetched (e.g. a custom mirror without one)."""
    try:
        text = _fetch(sums_url).decode("utf-8", "ignore")
    except Exception as err:
        logging.warning("checksums unavailable at %s: %s", sums_url, err)
        return None
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == filename:
            return parts[0].lower()
    return None


def _verified(url: str, sums_url: str) -> bytes:
    """Fetch `url` and raise on a checksum MISMATCH. Without a SUMS file, warn and
    proceed on verified TLS; the official release sources always publish one."""
    data = _fetch(url)
    filename = url.rsplit("/", 1)[-1]
    expected = _expected_sum(sums_url, filename)
    if expected is None:
        logging.warning("no checksum to verify %s (proceeding on verified TLS)", filename)
    elif hashlib.sha256(data).hexdigest() != expected:
        raise Exception(f"checksum mismatch for {filename}: expected {expected}")
    return data


def _make_exec(path: Path) -> None:
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def _terraform(ver: str, target: Path) -> None:
    base = f"{settings.TERRAFORM_BIN_REPO}/{ver}"
    data = _verified(
        f"{base}/terraform_{ver}_linux_amd64.zip", f"{base}/terraform_{ver}_SHA256SUMS"
    )
    zipfile.ZipFile(io.BytesIO(data)).extractall(target)


def _tofu(ver: str, target: Path) -> None:
    base = f"{_GITHUB}/opentofu/opentofu/releases/download/v{ver}"
    data = _verified(f"{base}/tofu_{ver}_linux_amd64.zip", f"{base}/tofu_{ver}_SHA256SUMS")
    zipfile.ZipFile(io.BytesIO(data)).extractall(target)


def _terragrunt(ver: str, target: Path) -> None:
    base = f"{_GITHUB}/gruntwork-io/terragrunt/releases/download/v{ver}"
    try:
        data = _verified(f"{base}/terragrunt_linux_amd64", f"{base}/SHA256SUMS")
    except requests.RequestException as err:
        raise Exception(
            f"could not download Terragrunt v{ver} ({err}). For a terragrunt stack the "
            "'version' must be a TERRAGRUNT release like v0.55.0 (not a terraform version); "
            "the terraform version is the tf_version engine option."
        ) from err
    (target / "terragrunt").write_bytes(data)


def _pulumi(ver: str, target: Path) -> None:
    base = f"{_GITHUB}/pulumi/pulumi/releases/download/v{ver}"
    data = _verified(f"{base}/pulumi-v{ver}-linux-x64.tar.gz", f"{base}/pulumi-{ver}-checksums.txt")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive.getmembers():
            if member.isfile():  # flat: pulumi/pulumi -> <target>/pulumi, never a path
                (target / os.path.basename(member.name)).write_bytes(
                    archive.extractfile(member).read()
                )
                _make_exec(target / os.path.basename(member.name))


INSTALLERS: dict[str, Callable[[str, Path], None]] = {
    "terraform": _terraform,
    "tofu": _tofu,
    "terragrunt": _terragrunt,
    "pulumi": _pulumi,
}


def _publish(staging: Path, target: Path, tool: str) -> None:
    """Move staged files into `target` with atomic renames, the tool binary last:
    a running process keeps its old inode and nobody can exec a half-written file."""
    for item in sorted(staging.iterdir(), key=lambda f: f.name == tool):
        if item.is_file():
            _make_exec(item)
            os.replace(item, target / item.name)


def install(tool: str, version: str) -> Path:
    """Return the directory holding `tool` at `version`, downloading it if missing.

    Safe across threads and processes sharing the directory: one downloader per
    tool+version holds a file lock, and files appear only via `os.replace`."""
    ver = checked_version(version)
    target = BIN_ROOT / version  # raw version: reconcile and cost rely on this path
    target.mkdir(parents=True, exist_ok=True)
    binary = target / tool
    if binary.is_file():
        return target
    with open(target / f".{tool}.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not binary.is_file():  # another holder may have installed it meanwhile
            logging.info("Downloading %s %s", tool, ver)
            staging = Path(tempfile.mkdtemp(dir=target, prefix=f".{tool}-"))
            try:
                INSTALLERS[tool](ver, staging)
                _publish(staging, target, tool)
            finally:
                shutil.rmtree(staging, ignore_errors=True)
    return target
