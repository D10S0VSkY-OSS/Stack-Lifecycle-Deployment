# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /workspaces/{ws}/tasks (v2)."""

from typing import Any

from pydantic import BaseModel, Field

from src.shared_kernel.application.pagination import PageQuery
from src.shared_kernel.domain.clock import utc_iso


class TaskQuery(PageQuery):
    deployment_id: int | None = Field(default=None, description="only this deployment's")


class TaskOut(BaseModel):
    id: str
    name: str | None
    action: str
    deployment_id: str | None
    project_id: str | None
    username: str
    created_at: str | None

    @classmethod
    def of(cls, row) -> TaskOut:
        return cls(
            id=row.task_id,
            name=row.task_name,
            action=row.action,
            deployment_id=None if row.deploy_id is None else str(row.deploy_id),
            project_id=None if row.project_id is None else str(row.project_id),
            username=row.username,
            created_at=None if row.created_at is None else utc_iso(row.created_at),
        )


class TaskStateOut(TaskOut):
    state: str = Field(description="Celery state: PENDING, STARTED, SUCCESS, FAILURE…")
    output: Any = Field(description="the worker's result or error, as v1 returns it")
