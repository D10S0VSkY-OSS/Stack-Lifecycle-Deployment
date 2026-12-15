# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/activity of /api/v2: the workspace's audit trail, newest first.

Entries carry no project, so reading them needs activity:read across the workspace.
"""

from typing import Annotated

from fastapi import APIRouter, Query

from src.activity_logs.application.dto import ActivityOut, ActivityQuery
from src.activity_logs.infrastructure.models import ActivityLogs
from src.deploy.infrastructure.sql_deployments import newest_first
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.pagination import Page
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires
from src.tenancy.infrastructure.scoped import ScopedRepository

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Activity"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires("activity:read")]


class SqlActivity(ScopedRepository):
    model = ActivityLogs

    def page(self, request, username: str | None) -> list[ActivityLogs]:
        query = self._query()
        if username:
            query = query.filter(ActivityLogs.username == username)
        return newest_first(query, ActivityLogs.id, request.cursor).limit(request.limit + 1).all()


@router.get("/activity", operation_id="list_activity", summary="Who did what, newest first")
def list_activity(
    context: Reader, db: DbSession, query: Annotated[ActivityQuery, Query()]
) -> PageOut[ActivityOut]:
    request = query.request()
    rows = SqlActivity(db, context.workspace_id).page(request, query.username)
    page = Page.of(rows, request, key_of=lambda r: str(r.id))
    items = [ActivityOut.of(r) for r in page.items]
    return PageOut[ActivityOut](items=items, next_cursor=page.next_cursor)
