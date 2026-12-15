# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A small in-process cache of recent answers, each kept for a few seconds.

Per process, so replicas each keep their own; callers put the workspace first in
every key so an answer never crosses workspaces.
"""

import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Hashable


class TtlCache:
    def __init__(self, seconds: float, size: int, clock: Callable[[], float] = time.monotonic):
        self._seconds, self._size, self._clock = seconds, size, clock
        self._rows: OrderedDict[Hashable, tuple[float, object]] = OrderedDict()
        self._lock = threading.Lock()

    def get_or_make(self, key: Hashable, make: Callable[[], object]):
        """The kept answer for key, else make() kept; errors are never kept."""
        now = self._clock()
        with self._lock:
            row = self._rows.get(key)
            if row and row[0] > now:
                return row[1]
        value = make()
        with self._lock:
            self._rows[key] = (now + self._seconds, value)
            self._rows.move_to_end(key)
            while len(self._rows) > self._size:
                self._rows.popitem(last=False)
        return value
