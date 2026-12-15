# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Use cases of /workspaces/{ws}/workflows (v2): the definitions."""

from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.tenancy.application.guards import found, require
from src.workflows.application.workflow_access import check_definition
from src.workflows.application.workflow_dto import WorkflowIn, WorkflowOut


def list_workflows(repo, request: PageRequest) -> PageOut[WorkflowOut]:
    page = Page.of(repo.newest_first(request.cursor, request.limit), request, lambda r: str(r.id))
    return PageOut[WorkflowOut](
        items=[WorkflowOut.of(r) for r in page.items], next_cursor=page.next_cursor
    )


def _stored(data: WorkflowIn) -> dict:
    return data.definition.model_dump(exclude_none=True, exclude_defaults=True)


def create_workflow(repo, context, place, checks, data: WorkflowIn) -> WorkflowOut:
    """place: (project id, squad); checks: (stack_visible, project_of)."""
    project_id, squad = place
    require(context, "workflows:write", project_id)
    definition = _stored(data)
    check_definition(context, definition, squad, *checks)
    row = repo.create(
        name=data.name,
        squad=squad,
        project_id=project_id,
        description=data.description,
        definition=definition,
        username=context.principal.username,
        created_at=utc_now(),
    )
    return WorkflowOut.of(row)


def replace_workflow(repo, context, place, checks, workflow_id: str, data: WorkflowIn):
    """A full replacement; moving it to another project needs write in both."""
    row = found(repo, workflow_id, "workflow")
    require(context, "workflows:write", row.project_id)
    project_id, squad = place
    require(context, "workflows:write", project_id)
    definition = _stored(data)
    check_definition(context, definition, squad, *checks)
    row.name, row.description, row.definition = data.name, data.description, definition
    row.squad, row.project_id, row.updated_at = squad, project_id, utc_now()
    repo.save()
    return WorkflowOut.of(row)


def delete_workflow(repo, context, workflow_id: str) -> None:
    row = found(repo, workflow_id, "workflow")
    require(context, "workflows:write", row.project_id)
    repo.delete(row)
