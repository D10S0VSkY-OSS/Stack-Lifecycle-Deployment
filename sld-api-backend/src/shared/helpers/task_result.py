# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A Celery task's result handle, always bound to SLD's app.

A bare AsyncResult(id) uses Celery's *current* app, which is thread-local: in the
thread pool that runs sync (v2) routes it is Celery's default app, whose result
backend is disabled, so reading the state raised instead of answering.
"""

from celery.result import AsyncResult

from config.celery_config import celery_app


def task_result(task_id: str) -> AsyncResult:
    return AsyncResult(str(task_id), app=celery_app)
