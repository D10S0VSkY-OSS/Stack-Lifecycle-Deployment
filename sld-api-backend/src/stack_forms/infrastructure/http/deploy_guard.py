# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Deploy variables on their way in (checked against the stack form, secrets
restored) and on their way out (secrets masked)."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.deploy.domain.output_refs import DEPLOYMENT_REF
from src.deploy.infrastructure import repositories as crud_deploys
from src.deploy.infrastructure.output_refs import Reader, unreadable_refs
from src.shared.helpers.get_data import check_squad_user
from src.stack_forms.application.forms import variable_errors
from src.stack_forms.domain.secrets import PLACEHOLDER, mask, restore, sensitive_names
from src.stack_forms.infrastructure.sql_forms import SqlStackForms
from src.stacks.infrastructure import repositories as crud_stacks
from src.tenancy.infrastructure.v1_scope import current_workspace
from src.users.infrastructure import repositories as crud_users


def checked_variables(
    db: Session,
    stack: Any,
    variables: dict[str, Any] | None,
    tfvar_file: str | None,
    stored: dict[str, Any] | None = None,
    *,
    reader: Reader,
) -> dict[str, Any]:
    """The variables to send to the worker: an unchanged secret placeholder takes
    the stored value; anything the stack form does not allow is refused (422), and so
    is an output reference to a deployment the reader (who saves it) cannot read."""
    resolved = restore(variables, stored)
    unreadable = unreadable_refs(db, current_workspace(db), resolved, reader)
    if unreadable:
        raise HTTPException(status_code=422, detail="Output reference: " + "; ".join(unreadable))
    kept = frozenset(n for n, v in (variables or {}).items() if v == PLACEHOLDER and n in resolved)
    # shortcut: a field with an output reference is not form-checked (its value is only
    # known at launch); OPA admission still sees the resolved value
    kept |= {n for n, v in resolved.items() if isinstance(v, str) and DEPLOYMENT_REF.search(v)}
    errors = variable_errors(SqlStackForms(db), stack, resolved, bool(tfvar_file), kept)
    if errors:
        raise HTTPException(status_code=422, detail="Invalid variables: " + "; ".join(errors))
    return resolved


def masked_variables(db: Session, stack_name: str, variables: dict | None) -> dict:
    stack = crud_stacks.get_stack_by_name(db, stack_name=stack_name)
    return mask(variables, sensitive_names(getattr(stack, "var_json", None)))


def source_variables(db: Session, user: Any, source_id: int | None, stack_name: str) -> dict | None:
    """Stored variables of the deployment being cloned, when the caller may see
    it and it runs the same stack; otherwise none (placeholders then drop)."""
    if not source_id:
        return None
    source = crud_deploys.get_deploy_by_id(db=db, deploy_id=source_id)
    if source is None or source.stack_name != stack_name:
        return None
    allowed = crud_users.is_master(db, user) or check_squad_user(user.squad, [source.squad])
    return source.variables if allowed else None
