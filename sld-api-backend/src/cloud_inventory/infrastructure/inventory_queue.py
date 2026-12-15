# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The listing runs on the scan worker (it holds the policy engine); the API waits for it."""

from celery.backends.redis import RedisBackend
from celery.exceptions import TimeoutError as CeleryTimeout
from celery.result import AsyncResult

from config.api import settings
from config.celery_config import celery_app
from src.scans.application.availability import require_scan_worker
from src.shared_kernel.domain.errors import UnavailableError, ValidationFailedError

TASK = "cloud inventory"
QUEUE = "prowler"
WAIT_SECONDS = 90  # the worker runs one job at a time: a long scan may hold it


class CeleryInventoryQueue:
    def listing(self, payload: dict) -> dict:
        require_scan_worker()
        sent = celery_app.send_task(TASK, args=[payload], queue=QUEUE, time_limit=WAIT_SECONDS)
        results = RedisBackend(app=celery_app, url=settings.SCAN_RESULTS_URL)
        sent = AsyncResult(sent.task_id, app=celery_app, backend=results)
        try:
            found = sent.get(timeout=WAIT_SECONDS, propagate=False, disable_sync_subtasks=False)
        except CeleryTimeout:
            sent.revoke()
            raise UnavailableError("the scan worker is busy, try again", "INVENTORY_BUSY") from None
        if not isinstance(found, dict):
            raise UnavailableError("the listing failed", "INVENTORY_FAILED")
        if found.get("error"):  # the cloud refused it (permissions, quota): say so, never []
            raise ValidationFailedError(str(found["error"])[:300], "INVENTORY_REFUSED")
        return found
