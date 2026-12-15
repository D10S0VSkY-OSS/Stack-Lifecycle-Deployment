# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""``${deployments.<id>.outputs.<name>}`` in deploy variables: checked twice.

On save, whoever writes the reference must be able to read the source deployment
(`unreadable_refs`), so nobody plants a reference for someone with more reach to run.
On every job (hand-run, scheduled, workflow step) the user it runs as must read it too
(`with_outputs`), and the resolved values go through the stack form. Missing,
unreadable or sensitive: refused (422), never sent with the reference left in.
"""

from collections.abc import Callable

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.deploy.domain import output_refs as refs
from src.deploy.infrastructure.models import Deploy
from src.deploy.infrastructure.remote_state import HttpRemoteState
from src.identity.domain.scope import request_scope
from src.identity.infrastructure.authz.policy import load_policy
from src.shared.contracts.tasks import DeployParams
from src.stack_forms.application.forms import variable_errors
from src.stack_forms.infrastructure.sql_forms import SqlStackForms
from src.stacks.infrastructure import repositories as crud_stacks
from src.tenancy.infrastructure.v1_scope import current_workspace
from src.users.infrastructure import repositories as crud_users

READ = "deployments:read"
Reader = Callable[[Deploy], bool]  # may this principal read that deployment?


def user_reader(db: Session, user) -> Reader:
    """A user's reach in the session's workspace (v1 routes, jobs)."""
    if user is None:
        return lambda _row: False
    loaded = []  # the policy, loaded on the first reference only

    def reads(row: Deploy) -> bool:
        if not loaded:
            loaded.append(load_policy(db, current_workspace(db)))
        policy = loaded[0]
        scope = request_scope(policy.workspace_id, row.project_id, row.environment_id)
        return user.id in policy.owners or policy.allows(user.id, scope, READ)

    return reads


def context_reader(context) -> Reader:
    """A v2 caller's reach, from its resolved workspace context."""
    return lambda row: context.allows(READ, row.project_id, row.environment_id)


def _source(db: Session, workspace_id, deployment_id: str, reads: Reader) -> Deploy:
    row = (
        db.query(Deploy)
        .filter(Deploy.id == int(deployment_id), Deploy.workspace_id == workspace_id)
        .first()
    )
    if row is None or not reads(row):
        # one answer for both: a reference never reveals a deployment you cannot read
        raise refs.UnresolvedReferenceError(f"deployment {deployment_id} is not readable")
    return row


def unreadable_refs(db: Session, workspace_id, variables, reads: Reader) -> list[str]:
    """Why each reference in variables may not be saved by this reader; empty: fine."""
    errors = []
    for deployment_id in sorted(refs.sources(variables or {}, refs.DEPLOYMENT_REF)):
        try:
            _source(db, workspace_id, deployment_id, reads)
        except refs.UnresolvedReferenceError as error:
            errors.append(str(error))
    return errors


def _lookups(db: Session, params: DeployParams, ids: set[str], state) -> dict[str, refs.Lookup]:
    workspace_id = current_workspace(db)
    user = crud_users.get_user_by_username(db, username=params.user)
    if user is None:
        raise refs.UnresolvedReferenceError("the job has no user to read outputs as")
    reads = user_reader(db, user)
    found = {}
    for deployment_id in ids:
        row = _source(db, workspace_id, deployment_id, reads)
        outputs = (state.read(row.state_key) or {}).get("outputs") or {}
        found[deployment_id] = refs.from_outputs(outputs, f"deployment {deployment_id}")
    return found


def with_outputs(db: Session, params: DeployParams, state=None) -> DeployParams:
    """params with every deployment output reference replaced by its value."""
    ids = refs.sources(params.variables, refs.DEPLOYMENT_REF)
    if not ids:
        return params
    try:
        lookups = _lookups(db, params, ids, state or HttpRemoteState())
        variables = refs.substitute(
            params.variables, refs.DEPLOYMENT_REF, lambda src, name: lookups[src](src, name)
        )
    except refs.UnresolvedReferenceError as error:
        raise HTTPException(status_code=422, detail=f"Output reference: {error}") from error
    _check_form(db, params, variables)
    return params.model_copy(update={"variables": variables})


def _check_form(db: Session, params: DeployParams, variables: dict) -> None:
    """The resolved values meet the stack form the references skipped on save."""
    stack = crud_stacks.get_stack_by_name(db, stack_name=params.stack_name)
    if stack is None:
        return  # the launch already refused an unknown stack
    linked = {
        n for n, v in (params.variables or {}).items() if refs.sources(v, refs.DEPLOYMENT_REF)
    }
    unlinked = frozenset(variables) - linked
    errors = variable_errors(
        SqlStackForms(db), stack, variables, bool(params.variables_file), unlinked
    )
    if errors:
        raise HTTPException(status_code=422, detail="Invalid variables: " + "; ".join(errors))
