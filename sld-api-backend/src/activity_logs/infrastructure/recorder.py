# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The audit line a v2 write leaves, as its v1 twin did, in the caller's workspace."""

from src.activity_logs.infrastructure.models import ActivityLogs
from src.shared_kernel.domain.clock import utc_now


def record(db, context, squads: list[str], action: str) -> None:
    db.add(
        ActivityLogs(
            workspace_id=context.workspace_id,
            username=context.principal.username,
            squad=squads,
            action=action[:200],
            created_at=utc_now(),
        )
    )
    db.commit()
