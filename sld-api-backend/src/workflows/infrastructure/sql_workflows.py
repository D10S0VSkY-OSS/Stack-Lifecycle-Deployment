# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workflows and their runs, of one workspace (v2)."""

from sqlalchemy.exc import IntegrityError

from src.shared_kernel.domain.errors import ConflictError
from src.tenancy.infrastructure.scoped import ProjectScopedRepository
from src.workflows.infrastructure.models import Workflow, WorkflowRun, WorkflowRunNode


class SqlWorkflows(ProjectScopedRepository):
    model = Workflow

    def save(self) -> None:
        """Names are unique per workspace: a clash is a 409."""
        try:
            self._db.commit()
        except IntegrityError:
            self._db.rollback()
            raise ConflictError("a workflow with that name exists", "WORKFLOW_NAME_TAKEN") from None

    def add(self, row: Workflow) -> Workflow:
        self._add(row)
        self.save()
        self._db.refresh(row)
        return row


class SqlWorkflowRuns(ProjectScopedRepository):
    model = WorkflowRun

    def nodes(self, run: WorkflowRun) -> list[WorkflowRunNode]:
        query = self._db.query(WorkflowRunNode).filter(
            WorkflowRunNode.workspace_id == self.workspace_id, WorkflowRunNode.run_id == run.id
        )
        return query.order_by(WorkflowRunNode.id.asc()).all()

    def page(self, cursor, limit: int, workflow_id: str | None) -> list[WorkflowRun]:
        query = self._query()
        if workflow_id and workflow_id.isdigit():
            query = query.filter(WorkflowRun.workflow_id == int(workflow_id))
        return self.newest_first(cursor, limit, query)
