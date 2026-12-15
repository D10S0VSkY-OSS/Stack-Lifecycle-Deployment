# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Scans of the session's workspace, executed by the scan worker."""

from sqlalchemy.orm import Session

from src.appsettings.infrastructure import repositories as crud_settings
from src.cloud_accounts.infrastructure import v1_accounts
from src.scans.application.run import DEFAULT_SCANNER
from src.scans.infrastructure import repositories as crud_scans
from src.scans.infrastructure.models import ScanResult
from src.shared.helpers.push_task import async_iac_scan, async_prowler_scan


class WorkerScanDesk:
    def __init__(self, db: Session) -> None:
        self._db = db

    def account(self, provider: str, account_id: int):
        return v1_accounts.find(self._db, provider, account_id)

    def default_scanner(self) -> str | None:
        return crud_settings.resolve(self._db, "SLD_DEFAULT_SCANNER", DEFAULT_SCANNER)

    def open_scan(self, **fields) -> ScanResult:
        return crud_scans.create_scan(self._db, **fields)

    def send_iac(self, scan: ScanResult, stack_id: int) -> None:
        async_iac_scan(
            scan_id=scan.id,
            stack_id=stack_id,
            scanner=scan.scanner,
            workspace_id=scan.workspace_id,
        )

    def send_account(self, scan: ScanResult) -> None:
        async_prowler_scan(
            scan_id=scan.id,
            provider=scan.provider,
            account_id=scan.account_id,
            workspace_id=scan.workspace_id,
        )
