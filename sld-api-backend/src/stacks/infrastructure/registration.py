# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Register a stack: read its variables from git, then store it.

The caller has checked who may; `stack` is the v1 StackCreate, squads included.
"""

from sqlalchemy.orm import Session

from src.integrations.infrastructure.git_token import resolve_git_token
from src.shared.helpers.push_task import sync_git
from src.stacks.infrastructure import repositories as crud_stacks
from src.tenancy.infrastructure.v1_scope import current_workspace


def read_variables(db: Session, stack) -> tuple[str, dict, list[str]]:
    """(task id, variables.tf as JSON, variable names) from a worker clone of the repo."""
    # A token from a matching integration lets private repos be cloned (host + squad).
    scope_squad = stack.squad_access[0] if stack.squad_access else "*"
    task_id, var_json = sync_git(
        db=db,
        workspace_id=str(current_workspace(db)),
        stack_name=stack.stack_name,
        git_repo=stack.git_repo,
        branch=stack.branch,
        project_path=stack.project_path,
        environment="default",
        squad="squad",
        name="default",
        git_token=resolve_git_token(db, stack.git_repo, scope_squad),
        iac_type=stack.iac_type or "terraform",
        engine_options=stack.engine_options or {},
    )
    return task_id, var_json, list(var_json["variable"].keys())


def register(db: Session, stack, user, stack_id: int | None = None):
    """Create, or replace the stack stack_id; answers the row."""
    return store(db, stack, user, read_variables(db, stack), stack_id)


def store(db: Session, stack, user, variables: tuple, stack_id: int | None = None):
    task_id, var_json, var_list = variables
    common = {
        "db": db,
        "stack": stack,
        "user_id": user.id,
        "username": user.username,
        "task_id": task_id,
        "var_json": var_json,
        "var_list": var_list,
        "squad_access": stack.squad_access,
    }
    if stack_id is None:
        return crud_stacks.create_new_stack(**common)
    return crud_stacks.update_stack(stack_id=stack_id, **common)
