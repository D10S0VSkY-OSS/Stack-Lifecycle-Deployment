# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Tell the other replicas a workspace's policy changed: Redis pub/sub `sld:authz:{ws}`.

Best effort by design: if Redis is down, every replica still drops its copy within the
cache TTL (5 s), so the worst case is a few seconds of stale policy, never an outage.
"""

import logging
import threading
import time
import uuid
from collections.abc import Callable

log = logging.getLogger(__name__)

CHANNEL_PREFIX = "sld:authz:"


class NoBus:
    """Single replica, or no Redis: the TTL alone bounds staleness."""

    def publish(self, workspace_id: uuid.UUID) -> None:
        pass

    def listen(self, drop: Callable[[uuid.UUID], None]) -> None:
        pass


class RedisBus:
    def __init__(self, host: str, port: int = 6379, password: str | None = None) -> None:
        import redis
        from redis.backoff import NoBackoff
        from redis.retry import Retry

        # No retries: a write waits on this publish, and the TTL covers a missed one.
        self._client = redis.Redis(
            host=host,
            port=port,
            password=password,
            socket_timeout=1,
            socket_connect_timeout=0.5,
            retry=Retry(NoBackoff(), 0),
        )
        # The subscriber waits for messages: no read timeout, a ping keeps it honest.
        self._subscriber = redis.Redis(
            host=host,
            port=port,
            password=password,
            socket_connect_timeout=0.5,
            health_check_interval=30,
        )
        self._listening = threading.Lock()
        self._started = False

    def publish(self, workspace_id: uuid.UUID) -> None:
        try:
            self._client.publish(f"{CHANNEL_PREFIX}{workspace_id}", "changed")
        except Exception:  # noqa: BLE001  (the TTL covers a lost message)
            log.warning("authz: could not publish the change of %s", workspace_id)

    def listen(self, drop: Callable[[uuid.UUID], None]) -> None:
        """Start the subscriber once, lazily: importing the app never connects."""
        with self._listening:
            if self._started:
                return
            self._started = True
        threading.Thread(target=self._loop, args=(drop,), daemon=True, name="authz-bus").start()

    def _loop(self, drop: Callable[[uuid.UUID], None]) -> None:
        while True:
            try:
                pubsub = self._subscriber.pubsub(ignore_subscribe_messages=True)
                pubsub.psubscribe(f"{CHANNEL_PREFIX}*")
                for message in pubsub.listen():
                    _deliver(message, drop)
            except Exception:  # noqa: BLE001  (reconnect; the TTL covers the gap)
                log.warning("authz: invalidation channel down, retrying in 5 s")
                time.sleep(5)


def _deliver(message: dict, drop: Callable[[uuid.UUID], None]) -> None:
    channel = message.get("channel")
    name = channel.decode() if isinstance(channel, bytes) else str(channel or "")
    try:
        drop(uuid.UUID(name.removeprefix(CHANNEL_PREFIX)))
    except ValueError:
        log.warning("authz: ignored message on %s", name)
