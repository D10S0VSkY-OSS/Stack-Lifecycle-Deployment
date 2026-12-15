# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Terraform state and lock rules, shared by every file or bucket backend.

A failed read or write must reach Terraform as an error: answered as "no state" or
"saved", it recreates or orphans real infrastructure. State holds secrets, so only
its id is ever logged.
"""

import json
import logging
from typing import Protocol

log = logging.getLogger(__name__)


class ObjectStore(Protocol):
    def read(self, name: str) -> bytes | None:
        """None only when the object does not exist; any other failure raises."""

    def write(self, name: str, data: bytes) -> None: ...

    def create(self, name: str, data: bytes) -> bool:
        """Atomic: False when the object already exists."""

    def delete(self, name: str) -> bool:
        """False when there was nothing to delete."""


class StateStorage:
    def __init__(self, store: ObjectStore, suffix: str = ".tfstate") -> None:
        self._store = store
        self._suffix = suffix

    def get(self, id: str):
        data = self._store.read(f"{id}{self._suffix}")
        log.info("state_read %s", id)
        return None if data is None else json.loads(data)

    def put(self, id: str, info: dict) -> None:
        self._store.write(f"{id}{self._suffix}", json.dumps(info).encode())
        log.info("state_write %s", id)

    def lock(self, id: str, info: dict):
        """(True, id) when taken; (False, the holder's lock info) when somebody has it."""
        name = f"{id}.lock"
        if self._store.create(name, json.dumps(info).encode()):
            log.info("lock %s", id)
            return True, id
        held = self._store.read(name)
        return False, json.loads(held) if held else {}

    def unlock(self, id: str, info: dict) -> bool:
        log.info("unlock %s", id)
        return self._store.delete(f"{id}.lock")
