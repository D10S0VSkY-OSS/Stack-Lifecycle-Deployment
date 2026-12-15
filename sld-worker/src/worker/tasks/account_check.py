# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The "cloud account check" task (API contract: shared/contracts/tasks.py)."""

from config.celery_config import celery_app
from src.worker.application.account_check import check_account


@celery_app.task(name="cloud account check", time_limit=60)
def cloud_account_check(payload: dict) -> dict:
    return check_account(payload.get("provider", ""), payload.get("secreto") or {})
