# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""An account's check: queued on the worker, written back when the account is read."""

import logging

from src.cloud_accounts.application.ports import CheckQueue, CloudAccounts, Clouds
from src.cloud_accounts.domain.providers import (
    NO_ACCESS,
    PENDING,
    READY,
    UNCHECKED,
    spec_of,
)
from src.shared_kernel.domain.clock import utc_now

KNOWN = {READY, NO_ACCESS}
log = logging.getLogger(__name__)


def queue_check(account, checks: CheckQueue, clouds: Clouds) -> None:
    """Custom accounts have nothing to call: they stay unchecked."""
    verdict = clouds.check_now(account)
    if verdict is not None:
        account.status, account.reason = verdict
        account.checked_at, account.check_task_id = utc_now(), None
        return
    if not spec_of(account.provider).checkable:
        account.status, account.reason, account.check_task_id = UNCHECKED, None, None
        return
    try:
        account.check_task_id = checks.enqueue(account.provider, clouds.job_credentials(account))
    except Exception:  # noqa: BLE001 - the broker is down: the account says so
        log.warning("account check not queued for %s", account.id, exc_info=True)
        account.status, account.reason, account.check_task_id = UNCHECKED, "check_unavailable", None
        return
    account.status, account.reason = PENDING, None


def settle(repo: CloudAccounts, account, checks: CheckQueue) -> None:
    """Write a finished check on the account, unless a newer one replaced it meanwhile."""
    if account.status != PENDING or not account.check_task_id:
        return
    try:
        found = checks.outcome(account.check_task_id)
    except Exception:  # noqa: BLE001 - the result store is down: read it next time
        log.warning("account check result unreadable for %s", account.id, exc_info=True)
        return
    if found is None:
        return
    status = found.get("status")
    reason = found.get("reason") if status in KNOWN else "check_failed"
    values = {
        "status": status if status in KNOWN else NO_ACCESS,
        "reason": (reason or None) and str(reason)[:200],
        "checked_at": utc_now(),
        "check_task_id": None,
    }
    if repo.settle(account.id, account.check_task_id, values):
        for name, value in values.items():
            setattr(account, name, value)
