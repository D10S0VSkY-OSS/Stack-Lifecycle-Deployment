# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Task state read from a thread-pool thread (where sync v2 routes run) uses SLD's
Celery app and its result backend, not Celery's thread-local default app."""

from concurrent.futures import ThreadPoolExecutor

from config.celery_config import celery_app
from src.shared.helpers.task_result import task_result


def test_a_result_read_in_another_thread_keeps_the_platform_backend(monkeypatch):
    backend = object()  # stands for the DB result backend, which tests cannot open
    monkeypatch.setattr(type(celery_app), "backend", property(lambda app: backend))
    with ThreadPoolExecutor(1) as pool:
        bound = pool.submit(lambda: task_result("t-1")).result()
    assert bound.app is celery_app and bound.backend is backend
