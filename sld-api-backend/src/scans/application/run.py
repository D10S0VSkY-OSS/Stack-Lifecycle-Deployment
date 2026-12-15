# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Run a Prowler security scan of a cloud account. Reused by the v2 scheduler
('security_scan' action) so scans can run on a cron."""

from typing import Protocol

from src.scans.application.availability import require_scan_worker

IAC_SCANNERS = {"checkov", "trivy"}
DEFAULT_SCANNER = "checkov"


class ScanDesk(Protocol):
    """The workspace's scans and accounts, and the worker that runs the scans."""

    def account(self, provider: str, account_id: int):
        """The bound account by its legacy id, or None."""

    def default_scanner(self) -> str | None: ...

    def open_scan(self, **fields):
        """A PENDING scan, committed before its job is sent."""

    def send_iac(self, scan, stack_id: int) -> None: ...

    def send_account(self, scan) -> None: ...


def run_account_scan_now(desk: ScanDesk, account_id: int, username: str) -> int:
    """Create a scan row + enqueue a Prowler scan of an AWS account. Returns the
    scan id. Raises ValueError if the account doesn't exist."""
    require_scan_worker()
    account = desk.account("aws", account_id)
    if account is None:
        raise ValueError(f"aws account {account_id} not found")
    row = desk.open_scan(
        provider="aws",
        account_id=account_id,
        squad=account.squad,
        environment=account.environment,
        username=username,
        scanner="prowler",
    )
    desk.send_account(row)
    return row.id


def resolve_scanner(desk: ScanDesk, requested: str | None) -> str:
    """The explicit request wins, else the admin default (SLD_DEFAULT_SCANNER), else
    checkov. Always one of the supported set."""
    if requested and requested.lower() in IAC_SCANNERS:
        return requested.lower()
    configured = (desk.default_scanner() or "").lower()
    return configured if configured in IAC_SCANNERS else DEFAULT_SCANNER


def start_iac_scan(desk: ScanDesk, stack, scanner: str, username: str):
    """A scan row stamped with the stack's first squad, and its queued task."""
    require_scan_worker()
    access = stack.squad_access or ["*"]
    squad = str(access[0] if isinstance(access, list) and access else "*")
    row = desk.open_scan(
        provider="iac",
        account_id=None,
        squad=squad,
        environment="static",
        username=username,
        scanner=scanner,
        target=stack.stack_name,
    )
    desk.send_iac(row, stack.id)
    return row


# Which scanner audits an account, by provider (the worker runs the same mapping).
ACCOUNT_SCANNER = {"kubernetes": "polaris"}


def start_account_scan(desk: ScanDesk, provider: str, account, username: str):
    """account: a v1 row of the provider (its id is the binding's legacy id)."""
    require_scan_worker()
    row = desk.open_scan(
        provider=provider,
        account_id=account.id,
        squad=account.squad,
        environment=account.environment,
        username=username,
        scanner=ACCOUNT_SCANNER.get(provider, "prowler"),
    )
    desk.send_account(row)
    return row
