# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The API reads task results the worker (Celery 5.7) writes to the DB backend."""

import pickle

from celery.backends.database import DatabaseBackend
from kombu.utils.encoding import ensure_bytes

from config.celery_config import celery_app


def _backend() -> DatabaseBackend:
    # Same serializer settings as the real one; sqlite so no DB driver is needed.
    return DatabaseBackend(app=celery_app, url="sqlite://")


def test_results_are_json_only():
    assert celery_app.conf.result_serializer == "json"
    assert celery_app.conf.task_serializer == "json"
    assert list(celery_app.conf.accept_content) == ["json"]


def test_reads_a_json_result_written_by_the_worker():
    backend = _backend()
    stored = ensure_bytes(backend.encode({"rc": 0, "stdout": '{"variable": {}}'}))
    assert stored.startswith(b"{")  # what made Celery 5.6 fail: "invalid load key, '{'"
    assert backend._decode_stored_result(stored) == {"rc": 0, "stdout": '{"variable": {}}'}


def test_reads_a_legacy_pickled_row_without_crashing():
    legacy = pickle.dumps({"rc": 0}, protocol=2)
    assert _backend()._decode_stored_result(legacy) == {"rc": 0}
