# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Idempotency-Key for queued work.

Per workspace, caller and target (method and path), a key keeps the request's
fingerprint and the first answer for 24 h: the same key with the same request
replays that answer, once the caller's rights are checked again, and queues
nothing; with a different body it is 422 IDEMPOTENCY_KEY_REUSED. A key whose first request is
still running answers 409, and a failed request frees its key for a retry.
"""

import hashlib
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

from src.shared_kernel.domain.errors import ConflictError, ValidationFailedError

TTL_SECONDS = 24 * 3600
PENDING = "pending"


class IdempotencyStore(Protocol):
    def claim(self, slot: str, record: str, ttl: int) -> str | None:
        """Store record if slot is free and answer None; else the stored record."""

    def finish(self, slot: str, record: str) -> None:
        """Replace the claim with the answer, keeping its expiry."""

    def drop(self, slot: str) -> None: ...


@dataclass(frozen=True)
class Answer:
    status: int
    body: dict


def fingerprint(method: str, path: str, body) -> str:
    canonical = json.dumps([method.upper(), path, body], sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


@dataclass(frozen=True)
class Slot:
    """Whose key it is: another caller or another target never shares the answer."""

    workspace_id: object
    user_id: int
    target: str  # method and path, resource id included

    def name(self, key: str) -> str:
        digest = hashlib.sha256(f"{self.user_id}|{self.target}|{key}".encode()).hexdigest()
        return f"idem:{self.workspace_id}:{digest}"


def _replay(stored: str, print_: str) -> Answer:
    record = json.loads(stored)
    if record["fingerprint"] != print_:
        raise ValidationFailedError(
            "this Idempotency-Key was used for a different request", "IDEMPOTENCY_KEY_REUSED"
        )
    if record.get("state") == PENDING:
        raise ConflictError("the first request with this key is still running", "IN_PROGRESS")
    return Answer(record["status"], record["body"])


async def once(
    store: IdempotencyStore,
    owner: Slot,
    key: str,
    print_: str,
    run: Callable[[], Awaitable[Answer]],
    recheck: Callable[[], None],
) -> Answer:
    """Run at most once per (owner, key); a replay answers what the first run did, once
    recheck (the caller's authorization, asked again now) lets it through."""
    slot = owner.name(key)
    claim = json.dumps({"fingerprint": print_, "state": PENDING})
    stored = store.claim(slot, claim, TTL_SECONDS)
    if stored is not None:
        recheck()
        return _replay(stored, print_)
    try:
        answer = await run()
    except BaseException:
        store.drop(slot)
        raise
    record = {"fingerprint": print_, "status": answer.status, "body": answer.body}
    store.finish(slot, json.dumps(record, default=str))
    return answer


class MemoryIdempotency:
    """In-process store for tests and single-process tools."""

    def __init__(self) -> None:
        self.records: dict[str, str] = {}

    def claim(self, slot: str, record: str, ttl: int) -> str | None:
        if slot in self.records:
            return self.records[slot]
        self.records[slot] = record
        return None

    def finish(self, slot: str, record: str) -> None:
        self.records[slot] = record

    def drop(self, slot: str) -> None:
        self.records.pop(slot, None)
