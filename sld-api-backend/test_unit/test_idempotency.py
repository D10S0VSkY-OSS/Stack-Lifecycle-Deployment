# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Idempotency-Key bookkeeping: replay, reuse, in progress, failure frees the key."""

import asyncio
import uuid

import pytest

from src.shared_kernel.application.idempotency import (
    Answer,
    MemoryIdempotency,
    Slot,
    fingerprint,
    once,
)
from src.shared_kernel.domain.errors import ConflictError, ValidationFailedError

WS = uuid.uuid4()
OWNER = Slot(WS, 1, "POST /d/1/plans")


def _run(store, key, print_, run, owner=OWNER, recheck=lambda: None):
    return asyncio.run(once(store, owner, key, print_, run, recheck))


def test_replay_reuse_and_other_workspaces():
    store, calls = MemoryIdempotency(), []

    async def run():
        calls.append(1)
        return Answer(202, {"n": len(calls)})

    plan = fingerprint("POST", "/d/1/plans", None)
    assert _run(store, "k", plan, run) == _run(store, "k", plan, run) == Answer(202, {"n": 1})
    with pytest.raises(ValidationFailedError):
        _run(store, "k", fingerprint("POST", "/d/1/plans", {"x": 1}), run)
    other_caller = Slot(WS, 2, OWNER.target)
    assert _run(store, "k", plan, run, owner=other_caller).body == {"n": 2}
    assert _run(store, "k", plan, run, owner=Slot(uuid.uuid4(), 1, OWNER.target)).body == {"n": 3}


def test_a_replay_asks_for_the_rights_again():
    store = MemoryIdempotency()
    plan = fingerprint("POST", "/d/1/plans", None)

    async def run():
        return Answer(202, {})

    _run(store, "k", plan, run)

    def revoked():
        raise PermissionError("gone")

    with pytest.raises(PermissionError):
        _run(store, "k", plan, run, recheck=revoked)


def test_in_progress_is_409_and_a_failure_frees_the_key():
    store = MemoryIdempotency()
    plan = fingerprint("POST", "/d/1/plans", None)

    async def nested():
        return _run(store, "k", plan, lambda: None)

    async def fail():
        with pytest.raises(ConflictError):
            await asyncio.to_thread(asyncio.run, nested())
        raise RuntimeError("queue down")

    with pytest.raises(RuntimeError):
        _run(store, "k", plan, fail)

    async def ok():
        return Answer(202, {})

    assert _run(store, "k", plan, ok).status == 202
