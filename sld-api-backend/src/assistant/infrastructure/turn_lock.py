# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""One turn at a time per person, across every API process, held in Redis."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress

import anyio
from redis.asyncio import Redis
from redis.exceptions import LockError, RedisError

from src.assistant.domain.model import ModelUnavailableError

BUSY = "another turn of this person is still running"
NO_LOCK = "the turn lock is not available (check Redis)"


class RedisTurnLock:
    def __init__(self, client: Redis, hold_seconds: float) -> None:
        self._client = client
        self._hold = hold_seconds
        """Longer than any turn: past it the lock of a dead process frees itself."""

    @asynccontextmanager
    async def __call__(self, user_id: int) -> AsyncGenerator[None]:
        lock = self._client.lock(
            f"sld:assistant:turn:{user_id}", timeout=self._hold, blocking_timeout=self._hold
        )
        try:
            if not await lock.acquire():
                raise ModelUnavailableError(BUSY)
        except RedisError as error:  # fail closed: two renewals at once end the sign-in
            raise ModelUnavailableError(NO_LOCK) from error
        try:
            yield
        finally:
            with anyio.CancelScope(shield=True), suppress(LockError, RedisError):
                await lock.release()
