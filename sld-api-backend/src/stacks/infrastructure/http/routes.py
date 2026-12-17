# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/stacks of /api/v2: stacks, their deploy form and a git preview."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status
from sqlalchemy.orm import Session

from src.activity_logs.infrastructure.recorder import record
from src.deploy.infrastructure import repositories as deployments
from src.shared.helpers.get_data import check_providers
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.stack_forms.application import forms
from src.stack_forms.application.dto import FormIn, FormOut, PreviewIn
from src.stack_forms.infrastructure.form_edits import check_form, preview
from src.stack_forms.infrastructure.sql_forms import SqlStackForms
from src.stacks.application import stacks as use_cases
from src.stacks.application.dto import StackCreate, StackOut, StackQuery, StackUpdate
from src.stacks.infrastructure.registration import register
from src.stacks.infrastructure.sql_stacks import SqlStacks
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere
from src.tenancy.infrastructure.sql_projects import SqlProjects
from src.tenancy.infrastructure.v1_scope import bind_workspace
from src.users.infrastructure.models import User

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Stacks"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires_somewhere("stacks:read")]
Writer = Annotated[WorkspaceContext, requires_somewhere("stacks:write")]
StackRef = Annotated[str, Path(max_length=20, description="stack id")]


def scoped_stacks(db: Session, context: WorkspaceContext) -> SqlStacks:
    bind_workspace(db, context.workspace_id)  # squads and v1 helpers resolve through it
    return SqlStacks(db, context.workspace_id)


def wiring(db: Session, context: WorkspaceContext):
    """(find a project by id or slug, register a v1 StackCreate as the caller)."""
    projects = SqlProjects(db, context.workspace_id)
    user = db.get(User, context.principal.user_id)

    def save(stack, stack_id):
        check_providers(stack_name=stack.stack_name)
        return register(db, stack, user, stack_id)

    return projects.find, save


@router.get("/stacks", operation_id="list_stacks", summary="Stacks you can see")
def list_stacks(
    context: Reader, db: DbSession, query: Annotated[StackQuery, Query()]
) -> PageOut[StackOut]:
    return use_cases.list_stacks(scoped_stacks(db, context), context, query.request())


@router.post(
    "/stacks",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_stack",
    summary="Register a stack; its variables are read from git",
    responses=error_responses(409),
)
def create_stack(
    data: StackCreate, context: Writer, db: DbSession, request: Request, response: Response
) -> StackOut:
    repo = scoped_stacks(db, context)
    created = use_cases.create_stack(repo, context, *wiring(db, context), data)
    record(db, context, [], f"Create Stack {created.name}")
    location = request.url_for("get_stack", **request.path_params, stack_id=created.id)
    response.headers["Location"] = str(location)
    return created


@router.get("/stacks/{stack_id}", operation_id="get_stack", summary="One stack")
def get_stack(stack_id: StackRef, context: Reader, db: DbSession) -> StackOut:
    return StackOut.of(use_cases.found(scoped_stacks(db, context), context, stack_id))


@router.patch(
    "/stacks/{stack_id}",
    operation_id="update_stack",
    summary="Change a stack; its variables are read again",
)
def update_stack(stack_id: StackRef, data: StackUpdate, context: Writer, db: DbSession) -> StackOut:
    repo = scoped_stacks(db, context)
    changed = use_cases.update_stack(repo, context, *wiring(db, context), stack_id, data)
    record(db, context, [], f"Update Stack {changed.name}")
    return changed


@router.delete(
    "/stacks/{stack_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_stack",
    summary="Delete a stack no deployment uses",
    responses=error_responses(409),
)
def delete_stack(stack_id: StackRef, context: Writer, db: DbSession) -> Response:
    def used_by(name):
        return deployments.count_deploys_by_stack(db, name)

    name = use_cases.delete_stack(scoped_stacks(db, context), context, stack_id, used_by)
    record(db, context, [], f"Delete Stack {name}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/stacks/{stack_id}/form", operation_id="get_stack_form", summary="Deploy form")
def get_stack_form(stack_id: StackRef, context: Reader, db: DbSession) -> FormOut:
    stack = use_cases.found(scoped_stacks(db, context), context, stack_id)
    return FormOut(**forms.stack_form(SqlStackForms(db), stack))


@router.put(
    "/stacks/{stack_id}/form", operation_id="put_stack_form", summary="Save the deploy form"
)
def put_stack_form(stack_id: StackRef, data: FormIn, context: Writer, db: DbSession) -> FormOut:
    stack = use_cases.found(scoped_stacks(db, context), context, stack_id)
    use_cases.may_write(context, stack)
    check_form(stack, data)
    saved = forms.save_form(SqlStackForms(db), stack, data.as_overlay(), context.principal.username)
    return FormOut(**saved)


@router.post(
    "/stacks/variables-previews",
    operation_id="preview_stack_variables",
    summary="Read a repo's variables into a form, without saving anything",
)
def preview_stack_variables(data: PreviewIn, context: Writer, db: DbSession) -> FormOut:
    bind_workspace(db, context.workspace_id)
    return preview(db, data, "*")
