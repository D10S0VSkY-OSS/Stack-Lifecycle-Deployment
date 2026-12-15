# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Idempotency records in Redis: SET NX claims, expiry does the 24 h cleanup."""

import redis

from config.api import settings


class RedisIdempotency:
    def __init__(self, client: redis.Redis | None = None) -> None:
        # Lazy: redis-py connects on the first command, not here.
        self._redis = client or redis.Redis(host=settings.CACHE_SERVER, port=6379, db=3)

    def claim(self, slot: str, record: str, ttl: int) -> str | None:
        if self._redis.set(slot, record, nx=True, ex=ttl):
            return None
        stored = self._redis.get(slot)
        return stored.decode() if isinstance(stored, bytes) else stored

    def finish(self, slot: str, record: str) -> None:
        self._redis.set(slot, record, keepttl=True)

    def drop(self, slot: str) -> None:
        self._redis.delete(slot)
