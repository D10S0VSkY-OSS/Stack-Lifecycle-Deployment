# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Scans, governance runs and the cloud inventory all need the scan worker."""

from config.api import settings
from src.shared_kernel.domain.errors import UnavailableError


def require_scan_worker() -> None:
    """Refuse before anything is stored: a job nobody consumes would wait for ever."""
    if not settings.SCAN_WORKER:
        raise UnavailableError(
            "this installation has no scan worker (it is part of the Pro edition)",
            "SCAN_WORKER_DISABLED",
        )
