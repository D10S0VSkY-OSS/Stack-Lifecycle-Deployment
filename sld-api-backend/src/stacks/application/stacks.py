# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Use cases of /workspaces/{ws}/stacks (v2).

A stack names the projects that may deploy it (none: every one). It is visible to
whoever reads stacks in one of them, and only whoever writes stacks in all of them
changes it; a stack for every project needs stacks:write across the workspace.
"""

from collections.abc import Callable

from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.errors import ConflictError, ForbiddenError, NotFoundError
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.stacks.application.dto import StackCreate, StackOut, StackUpdate
from src.stacks.domain import stacks as v1

FindProject = Callable[[str], object]


def _ids(row) -> list:
    return [str(p) for p in row.project_ids or []]


def visible(context, row) -> bool:
    reach = context.visible_projects("stacks:read")
    ids = _ids(row)
    return reach is None or not ids or any(i in {str(p) for p in reach} for i in ids)


def _may_write(context, project_ids: list) -> None:
    allowed = all(context.allows("stacks:write", p) for p in project_ids)
    if not (allowed if project_ids else context.allows("stacks:write")):
        raise ForbiddenError("missing permission stacks:write", "PERMISSION_DENIED")


def found(repo, context, stack_id: str):
    row = repo.find(stack_id)
    if row is None or not visible(context, row):
        raise NotFoundError("no such stack")
    return row


def list_stacks(repo, context, request: PageRequest) -> PageOut[StackOut]:
    rows = [r for r in repo.newest_first(request.cursor) if visible(context, r)]
    page = Page.of(rows[: request.limit + 1], request, key_of=lambda r: str(r.id))
    return PageOut[StackOut](
        items=[StackOut.of(r) for r in page.items], next_cursor=page.next_cursor
    )


def _squads(find_project: FindProject, refs: list[str]) -> tuple[list, list[str]]:
    projects = []
    for ref in refs:
        project = find_project(ref)
        if project is None:
            raise NotFoundError("no such project")
        projects.append(project)
    squads = [p.legacy_squad or p.slug for p in projects] or ["*"]
    return [p.id for p in projects], squads


def _legacy(fields: dict, squads: list[str]) -> v1.StackCreate:
    return v1.StackCreate(**fields, squad_access=squads)


def check_new(repo, context, find_project, data: StackCreate) -> list[str]:
    """The v1 squads of a stack the caller may register under a free name."""
    ids, squads = _squads(find_project, data.projects)
    _may_write(context, ids)
    if repo.named(data.name) is not None:
        raise ConflictError("a stack with that name exists", "STACK_NAME_TAKEN")
    return squads


def create_stack(repo, context, find_project, register, data: StackCreate) -> StackOut:
    squads = check_new(repo, context, find_project, data)
    fields = data.model_dump(exclude={"name", "projects"}) | {"stack_name": data.name}
    return StackOut.of(register(_legacy(fields, squads), None))


def _current(row) -> dict:
    keep = ("git_repo", "branch", "project_path", "iac_type", "tf_version", "engine_options")
    fields = {name: getattr(row, name) for name in keep}
    fields |= {"description": row.description or "", "tags": row.tags or []}
    fields |= {"icon_path": row.icon_path or "", "icon": row.icon, "stack_name": row.stack_name}
    return fields | {"requires_admin_approval": bool(row.requires_admin_approval)}


def update_stack(repo, context, find_project, register, stack_id, data: StackUpdate) -> StackOut:
    row = found(repo, context, stack_id)
    _may_write(context, _ids(row))
    changes = data.model_dump(exclude_unset=True, exclude={"projects"})
    squads = row.squad_access or ["*"]
    if data.projects is not None:
        ids, squads = _squads(find_project, data.projects)
        _may_write(context, ids)
    lifting = row.requires_admin_approval and changes.get("requires_admin_approval") is False
    if lifting and not context.allows("deployments:approve"):
        raise ForbiddenError("only an approver lifts the approval gate", "PERMISSION_DENIED")
    return StackOut.of(register(_legacy(_current(row) | changes, squads), row.id))


def delete_stack(repo, context, stack_id: str, deployments_of: Callable[[str], int]) -> str:
    row = found(repo, context, stack_id)
    _may_write(context, _ids(row))
    if deployments_of(row.stack_name):
        raise ConflictError("deployments still use this stack", "STACK_IN_USE")
    repo.delete(row)
    return row.stack_name


def check_projects(context, find_project: FindProject, refs: list[str]) -> None:
    """Refused unless the caller may write stacks in every one of these projects."""
    ids, _ = _squads(find_project, refs)
    _may_write(context, ids)


def may_write(context, row) -> None:
    _may_write(context, _ids(row))
