# SPDX-License-Identifier: MIT
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The light edition has no scan worker: refuse, and leave no pending row behind."""

from types import SimpleNamespace

import pytest

from config.api import settings
from src.cloud_inventory.infrastructure.inventory_queue import CeleryInventoryQueue
from src.policies.application.run import run_policy_now
from src.policies.infrastructure.custodian_runner import CustodianRunner
from src.scans.application import run
from src.scans.infrastructure.models import ScanResult
from src.scans.infrastructure.scan_desk import WorkerScanDesk
from src.shared_kernel.domain.errors import UnavailableError

STACK = SimpleNamespace(id=1, stack_name="db", squad_access=["*"])
ACCOUNT = SimpleNamespace(id=1, squad="s", environment="dev")


@pytest.mark.parametrize(
    "start",
    [
        lambda db: run.start_iac_scan(WorkerScanDesk(db), STACK, "checkov", "ana"),
        lambda db: run.start_account_scan(WorkerScanDesk(db), "aws", ACCOUNT, "ana"),
        lambda db: run.run_account_scan_now(WorkerScanDesk(db), 1, "ana"),
        lambda db: run_policy_now(CustodianRunner(db), 1, "ana"),
        lambda db: CeleryInventoryQueue().listing({}),
    ],
)
def test_refused_without_a_scan_worker(start, sqlite_db, monkeypatch):
    monkeypatch.setattr(settings, "SCAN_WORKER", False)
    with pytest.raises(UnavailableError) as refused:
        start(sqlite_db)
    assert refused.value.code == "SCAN_WORKER_DISABLED"
    assert sqlite_db.query(ScanResult).count() == 0
