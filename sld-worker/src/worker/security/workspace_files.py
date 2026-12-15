# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Every file SLD writes into a run dir, which holds the tenant's checkout.

The repository chooses what sits at any path in it, so a planted symlink (on the
file or on a parent directory, such as a symlinked project_path) would turn our
write into a write anywhere the worker can reach. A write here must land on a
regular file, or a new one, whose real directory stays inside the run dir.
"""

import os
import stat
from pathlib import Path

_FLAGS = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK


class UnsafeWorkspaceWrite(ValueError):
    """The target escapes the run dir or is not a regular file: nothing is written."""


def _checked_target(root: Path, target: Path) -> Path:
    real_root = root.resolve(strict=True)
    real_dir = target.parent.resolve(strict=True)
    if real_dir != real_root and real_root not in real_dir.parents:
        raise UnsafeWorkspaceWrite(f"{target.name} would be written outside the run dir")
    checked = real_dir / target.name
    if checked.is_symlink() or (checked.exists() and not checked.is_file()):
        raise UnsafeWorkspaceWrite(f"{target.name} in the repository is not a regular file")
    return checked


def write_inside(root: Path, target: Path, data: str | bytes) -> None:
    """Write `data` to `target` (0600 when created), refused unless safe as above."""
    fd = os.open(_checked_target(root, target), _FLAGS, 0o600)
    with os.fdopen(fd, "wb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise UnsafeWorkspaceWrite(f"{target.name} in the repository is not a regular file")
        handle.write(data.encode() if isinstance(data, str) else data)


_READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
MAX_READ_FILES = 50  # Coin's own caps: 50 plans, 20 MB per request
MAX_READ_BYTES = 20 * 1024 * 1024


def read_inside(root: Path, paths: list[Path]) -> list[str]:
    """Read regular files under `root` for sending elsewhere (Coin), refusing a
    symlinked root, any symlink or file whose real path leaves `root`, and more than
    MAX_READ_FILES files or MAX_READ_BYTES in total."""
    if root.is_symlink():
        raise UnsafeWorkspaceWrite(f"{root.name} is a symlink")
    if len(paths) > MAX_READ_FILES:
        raise UnsafeWorkspaceWrite(f"more than {MAX_READ_FILES} files under {root.name}")
    real_root, left, found = root.resolve(strict=True), MAX_READ_BYTES, []
    for path in paths:
        real = path.resolve(strict=True)
        if path.is_symlink() or real_root not in real.parents:
            raise UnsafeWorkspaceWrite(f"{path.name} is outside {root.name} or a symlink")
        with os.fdopen(os.open(path, _READ), "rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                raise UnsafeWorkspaceWrite(f"{path.name} is not a regular file")
            data = handle.read(left + 1)
        left -= len(data)
        if left < 0:
            raise UnsafeWorkspaceWrite(f"files under {root.name} exceed {MAX_READ_BYTES} bytes")
        found.append(data.decode())
    return found
