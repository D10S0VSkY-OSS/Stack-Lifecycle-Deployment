# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Policy runs: rows of the session's workspace, executed by the scan worker."""

from sqlalchemy.orm import Session

from src.policies.infrastructure import repositories as crud
from src.policies.infrastructure.account_binding import check_bound
from src.policies.infrastructure.models import Policy, PolicyRun
from src.shared.helpers.push_task import async_custodian_run


class CustodianRunner:
    def __init__(self, db: Session) -> None:
        self._db = db

    def policy(self, policy_id: int) -> Policy | None:
        return crud.get_policy(self._db, policy_id)

    def check_account(self, policy: Policy) -> None:
        check_bound(
            self._db, policy.workspace_id, policy.provider, policy.account_id, policy.project_id
        )

    def open_run(self, policy: Policy, username: str) -> PolicyRun:
        return crud.create_run(self._db, policy_id=policy.id, mode=policy.mode, username=username)

    def send(self, policy: Policy, run: PolicyRun, compiled: dict) -> None:
        async_custodian_run(
            run_id=run.id,
            account_id=policy.account_id,
            region=policy.region or "",
            policy=compiled,
            mode=policy.mode,
            workspace_id=run.workspace_id,
            provider=policy.provider,
        )
