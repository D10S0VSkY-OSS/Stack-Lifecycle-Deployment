# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Windowed counters for the login throttle: Redis when there is one (shared by every
replica), else memory in this process."""

import logging
import threading
import time
from collections.abc import Callable
from typing import Protocol

log = logging.getLogger(__name__)

MAX_TRACKED = 50_000


class CounterFull(Exception):
    """No room for a new key: the caller treats it as blocked (fail closed)."""


class Counters(Protocol):
    def hit(self, key: str, window: int) -> int:
        """Count one more in the key's window (opened by the first hit); answer the total."""
        ...

    def count(self, key: str) -> int: ...

    def clear(self, key: str) -> None: ...

    def claim(self, key: str, seconds: float) -> float:
        """Take the key for `seconds` if free (answer 0), else answer the seconds left."""
        ...


class MemoryCounters:
    """Only expired windows are evicted, so made-up keys can never push a real account's
    counter out; when full of live windows a new key is refused instead."""

    def __init__(self, clock: Callable[[], float] = time.monotonic, limit: int = MAX_TRACKED):
        self._clock, self._limit = clock, limit
        self._windows: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()  # API routes run in a thread pool

    def _live(self, key: str) -> tuple[int, float] | None:
        found = self._windows.get(key)
        return found if found and found[1] > self._clock() else None

    def _make_room(self) -> None:
        now = self._clock()
        for key in [k for k, (_, ends) in self._windows.items() if ends <= now]:
            del self._windows[key]
        if len(self._windows) >= self._limit:
            raise CounterFull("login throttle is full")

    def hit(self, key: str, window: int) -> int:
        with self._lock:
            live = self._live(key)
            if live is None and len(self._windows) >= self._limit:
                self._make_room()
            total, ends = live or (0, self._clock() + window)
            self._windows[key] = (total + 1, ends)
            return total + 1

    def count(self, key: str) -> int:
        live = self._live(key)
        return live[0] if live else 0

    def clear(self, key: str) -> None:
        with self._lock:
            self._windows.pop(key, None)

    def claim(self, key: str, seconds: float) -> float:
        with self._lock:
            live = self._live(key)
            if live:
                return live[1] - self._clock()
            if len(self._windows) >= self._limit:
                self._make_room()
            self._windows[key] = (1, self._clock() + seconds)
            return 0.0


class RedisCounters:
    """INCR plus EXPIRE NX: the window starts at the first hit and Redis drops it after.
    If Redis fails, this process falls back to memory rather than letting anyone through."""

    PREFIX = "sld:login:"

    def __init__(self, client, fallback: Counters | None = None) -> None:
        self._client = client
        self._fallback = fallback or MemoryCounters()

    def _safely(self, action: Callable[[], float], backup: Callable[[], float]):
        try:
            return action()
        except Exception:  # noqa: BLE001 - any Redis failure: keep counting locally
            log.warning("login throttle: Redis unavailable, counting in memory")
            return backup()

    def hit(self, key: str, window: int) -> int:
        def redis_hit() -> int:
            pipe = self._client.pipeline()
            pipe.incr(self.PREFIX + key)
            pipe.expire(self.PREFIX + key, window, nx=True)
            return int(pipe.execute()[0])

        return self._safely(redis_hit, lambda: self._fallback.hit(key, window))

    def count(self, key: str) -> int:
        return self._safely(
            lambda: int(self._client.get(self.PREFIX + key) or 0),
            lambda: self._fallback.count(key),
        )

    def clear(self, key: str) -> None:
        self._safely(lambda: self._client.delete(self.PREFIX + key), lambda: 0)
        self._fallback.clear(key)

    # One round trip, so no other caller can slip between the SET and the PTTL. A key with
    # no TTL left (expiring right now, or none) counts as taken for a whole interval.
    CLAIM = """
    if redis.call('SET', KEYS[1], 1, 'NX', 'PX', ARGV[1]) then return 0 end
    local left = redis.call('PTTL', KEYS[1])
    if left <= 0 then return tonumber(ARGV[1]) end
    return left
    """

    def claim(self, key: str, seconds: float) -> float:
        def redis_claim() -> float:
            millis = max(1, int(seconds * 1000))
            return int(self._client.eval(self.CLAIM, 1, self.PREFIX + key, millis)) / 1000

        return self._safely(redis_claim, lambda: self._fallback.claim(key, seconds))


def counters_from_env() -> Counters:
    from config.api import settings

    if not settings.CACHE_SERVER:
        return MemoryCounters()
    import redis

    client = redis.Redis(
        host=settings.CACHE_SERVER,
        port=6379,
        password=settings.CACHE_PASSWD or None,
        socket_timeout=1,
        socket_connect_timeout=0.5,
    )
    return RedisCounters(client)
