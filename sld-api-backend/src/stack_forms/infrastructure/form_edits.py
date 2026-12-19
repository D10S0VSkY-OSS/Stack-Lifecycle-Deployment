# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Form edits shared by v1 and v2: the preview from git and the checks on a saved form."""

from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.infrastructure.git_token import resolve_git_token
from src.shared.helpers.push_task import sync_git
from src.stack_forms.application import forms as uc
from src.stack_forms.application.dto import FormIn, FormOut, PreviewIn
from src.stack_forms.domain.secrets import sensitive_names
from src.tenancy.infrastructure.v1_scope import current_workspace


def preview(db: Session, data: PreviewIn, squad: str) -> FormOut:
    """Parse a repo's variables.tf into a form, unsaved."""
    # One workspace per request: concurrent previews never share a clone dir,
    # and the worker's git-pull task removes it when done.
    _task_id, var_json = sync_git(
        db=db,
        workspace_id=str(current_workspace(db)),
        stack_name="preview",
        git_repo=data.git_repo,
        branch=data.branch,
        project_path=data.project_path or "",
        environment="default",
        squad="squad",
        name=f"preview-{uuid4().hex}",
        git_token=resolve_git_token(db, data.git_repo, squad),
        iac_type=data.iac_type,
        engine_options=data.engine_options,
    )
    return FormOut(**uc.preview_form(var_json))


def check_form(stack, data: FormIn) -> None:
    """Secrets take no pattern or options, and no condition watches one (422)."""
    secret = sensitive_names(stack.var_json)
    probing = sorted(n for n, f in data.fields.items() if n in secret and (f.pattern or f.options))
    if probing:
        detail = f"Sensitive variables take no pattern or options: {', '.join(probing)}"
        raise HTTPException(status_code=422, detail=detail)
    watching = sorted(
        n for n, f in data.fields.items() if f.visible_when and f.visible_when.field in secret
    )
    if watching:
        detail = f"Conditions cannot depend on sensitive variables: {', '.join(watching)}"
        raise HTTPException(status_code=422, detail=detail)
