# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import os
import tempfile
from pathlib import Path

from storage.objects import StateStorage


class DiskStore:
    def __init__(self, root: str) -> None:
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)

    def read(self, name: str) -> bytes | None:
        try:
            return (self._root / name).read_bytes()
        except FileNotFoundError:
            return None

    def write(self, name: str, data: bytes) -> None:
        """Written aside and renamed: a crash leaves the old state, never half of one."""
        descriptor, aside = tempfile.mkstemp(dir=self._root, prefix=".writing-")
        try:
            with os.fdopen(descriptor, "wb") as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            os.replace(aside, self._root / name)
        except BaseException:
            Path(aside).unlink(missing_ok=True)
            raise

    def create(self, name: str, data: bytes) -> bool:
        try:
            with open(self._root / name, "xb") as file:
                file.write(data)
        except FileExistsError:
            return False
        return True

    def delete(self, name: str) -> bool:
        try:
            (self._root / name).unlink()
        except FileNotFoundError:
            return False
        return True


def build() -> StateStorage:
    # No suffix: states saved by earlier releases keep their file names.
    return StateStorage(DiskStore(os.getenv("SLD_STATE_DIR", "/tmp/.remote_states")), suffix="")
