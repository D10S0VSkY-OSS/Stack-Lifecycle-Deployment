# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Account checks as a Celery task on the worker (devportal ran a Kubernetes Job).

The worker only answers {"status", "reason"} as the task result; the API writes it on
the account when it next reads it (application/checks.py), so the worker never
touches the database.
"""

from celery.result import AsyncResult
from fastapi.encoders import jsonable_encoder

from config.celery_config import celery_app
from src.shared.contracts.tasks import TaskName

FAILED_STATES = {"FAILURE", "REVOKED"}
CHECK_SECONDS = 60


class CeleryCheckQueue:
    def enqueue(self, provider: str, secreto) -> str:
        payload = {"provider": provider, "secreto": jsonable_encoder(secreto)}
        sent = celery_app.send_task(
            TaskName.ACCOUNT_CHECK, args=[payload], queue="any", time_limit=CHECK_SECONDS
        )
        return sent.task_id

    def outcome(self, task_id: str) -> dict | None:
        """The check's verdict once it ended; None while it waits or runs."""
        found = AsyncResult(task_id, app=celery_app)
        if found.state in FAILED_STATES:
            return {"status": "no_access", "reason": "check_failed"}
        if found.state != "SUCCESS":
            return None
        result = found.result if isinstance(found.result, dict) else {}
        return {"status": result.get("status"), "reason": result.get("reason")}
