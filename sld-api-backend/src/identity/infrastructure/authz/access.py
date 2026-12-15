# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The access decider: one policy per workspace, cached a few seconds, fail closed.

A change made here drops the local copy at once and tells the other replicas; a replica
that misses the message sees the change when its copy expires (ttl).
"""

import logging
import threading
import time
import uuid
from collections.abc import Callable

from sqlalchemy.orm import Session

from src.identity.infrastructure.authz.invalidation import NoBus
from src.identity.infrastructure.authz.policy import WorkspacePolicy, load_policy
from src.shared_kernel.domain.errors import UnavailableError

log = logging.getLogger(__name__)

DEFAULT_TTL = 5.0


class AccessUnavailableError(UnavailableError):
    """The policy could not be loaded: nobody is allowed anything (503)."""

    code = "ACCESS_UNAVAILABLE"


class AccessDecider:
    def __init__(
        self,
        ttl: float = DEFAULT_TTL,
        bus=None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ttl, self._bus, self._clock = ttl, bus or NoBus(), clock
        self._cache: dict[uuid.UUID, tuple[float, WorkspacePolicy]] = {}
        self._lock = threading.Lock()

    def policy(self, db: Session, workspace_id: uuid.UUID) -> WorkspacePolicy:
        self._bus.listen(self.drop)
        with self._lock:
            cached = self._cache.get(workspace_id)
        if cached and cached[0] > self._clock():
            return cached[1]
        try:
            policy = load_policy(db, workspace_id)
        except Exception as error:  # fail closed on any load error
            log.exception("authz: could not load the policy of %s", workspace_id)
            raise AccessUnavailableError("authorization unavailable, try again") from error
        with self._lock:
            self._cache[workspace_id] = (self._clock() + self._ttl, policy)
        return policy

    def drop(self, workspace_id: uuid.UUID) -> None:
        with self._lock:
            self._cache.pop(workspace_id, None)

    def invalidate(self, workspace_id: uuid.UUID) -> None:
        """After a committed change: here at once, elsewhere through the bus."""
        self.drop(workspace_id)
        self._bus.publish(workspace_id)


def decider_from_env() -> AccessDecider:
    """Redis bus on the cache the API already uses (settings.CACHE_SERVER; BROKER_SERVER
    may be RabbitMQ). Unreachable Redis: each replica still converges by the TTL."""
    from config.api import settings
    from src.identity.infrastructure.authz.invalidation import RedisBus

    if not settings.CACHE_SERVER:
        log.warning("authz: no invalidation bus, replicas converge by the %ss TTL", DEFAULT_TTL)
        return AccessDecider()
    password = settings.CACHE_PASSWD or None
    return AccessDecider(bus=RedisBus(settings.CACHE_SERVER, 6379, password))
