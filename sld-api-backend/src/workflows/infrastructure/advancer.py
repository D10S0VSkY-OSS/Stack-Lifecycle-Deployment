# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Moves running workflows on with no page open, as whoever started each run."""

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from src.shared_kernel.domain.errors import ForbiddenError
from src.tenancy.infrastructure import legacy_rows
from src.tenancy.infrastructure.acting import context_of
from src.users.infrastructure import repositories as users
from src.workflows.application.runner import advance_run
from src.workflows.application.workflow_access import check_steps
from src.workflows.infrastructure.models import WorkflowRun
from src.workflows.infrastructure.workflow_desk import SqlWorkflowDesk

log = logging.getLogger(__name__)
STALE = timedelta(days=7)  # left waiting that long: its page still moves it


def _may_go_on(db: Session, desk: SqlWorkflowDesk, run: WorkflowRun, policy) -> bool:
    """Rights are asked again: they can change while a run waits."""
    user = users.get_user_by_username(db, username=run.username) if run.username else None
    if user is None or not user.is_active:
        return False
    context, ws = context_of(run.workspace_id, policy, user), run.workspace_id
    if not context.allows("workflows:run", run.project_id):
        return False
    specs = {node.key: node.spec or {} for node in desk.nodes(run.id)}
    try:
        check_steps(
            context,
            specs,
            run.squad,
            run.action or "apply",
            lambda squad: legacy_rows.project_of_squad(db.connection(), ws, squad),
        )
    except ForbiddenError:
        return False
    return True


async def advance_all(db: Session, policy, now: datetime, time_left: Callable[[], bool]) -> int:
    """Every run in progress of the session's workspace."""
    desk, moved = SqlWorkflowDesk(db), 0
    ids = [
        run_id
        for (run_id,) in db.query(WorkflowRun.id)
        .filter(WorkflowRun.status == "RUNNING", WorkflowRun.created_at > now - STALE)
        .order_by(WorkflowRun.updated_at, WorkflowRun.id)
    ]
    for run_id in ids:
        if not time_left():
            break
        run = desk.run(run_id)
        try:
            if run is not None and _may_go_on(db, desk, run, policy):
                await advance_run(desk, run_id)
                moved += 1
        except Exception:
            db.rollback()
            log.exception("workflow run %s did not move", run_id)
    return moved
