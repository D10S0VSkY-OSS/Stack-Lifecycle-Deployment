# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Use cases of /workspaces/{ws}/deployments (v2).

Every permission is asked where the deployment lives (its project and environment).
Reads go through a repository already narrowed to the projects the caller reaches, so
another project's or tenant's deployment is a 404, never a 403.
"""

from types import SimpleNamespace

from src.deploy.application.dto import (
    DeploymentCreate,
    DeploymentOut,
    VariablesOut,
)
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import NotFoundError
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.tenancy.application.guards import require  # noqa: F401  (re-exported)


def found(repo, deployment_id: str):
    row = repo.find(deployment_id)
    if row is None:
        raise NotFoundError("no such deployment")
    return row


def out(repo, row) -> DeploymentOut:
    """One deployment with its derived cloud and engine."""
    return DeploymentOut.of(row, repo.kinds([row])[row.id])


def list_deployments(repo, request: PageRequest, **filters) -> PageOut[DeploymentOut]:
    page = Page.of(repo.page(request, **filters), request, key_of=lambda r: str(r.id))
    kinds = repo.kinds(page.items)
    return PageOut[DeploymentOut](
        items=[DeploymentOut.of(r, kinds[r.id]) for r in page.items], next_cursor=page.next_cursor
    )


def variables_of(repo, masked, deployment_id: str) -> VariablesOut:
    row = found(repo, deployment_id)
    return VariablesOut(variables=masked(row.stack_name, row.variables))


def legacy_create(data: DeploymentCreate, place) -> SimpleNamespace:
    """The v1 DeployCreate shape launch_deployment reads."""
    return SimpleNamespace(
        name=data.name,
        squad=place.squad,
        stack_name=data.stack,
        stack_branch=data.branch or "",
        environment=place.environment,
        start_time=data.start_time,
        destroy_time=data.destroy_time,
        tfvar_file=data.tfvar_file or "",
        project_path=data.project_path or "",
        variables=data.variables,
        source_deploy_id=data.source_deployment_id,
        tags=data.tags,
        tf_version=data.tf_version,
        webhook_url=data.webhook_url,
    )


def source_variables(repo, context, data: DeploymentCreate) -> dict | None:
    """Stored variables (secrets included) of the deployment being cloned: only one of
    the same stack the caller may change; reading it is not enough. Else none."""
    if not data.source_deployment_id:
        return None
    source = repo.find(str(data.source_deployment_id))
    if source is None or source.stack_name != data.stack:
        return None
    if not context.allows("deployments:write", source.project_id, source.environment_id):
        return None
    return source.variables


def check_stack_reach(stack, place, visible) -> None:
    """The stack exists here, the caller sees it and it serves the target project."""
    allowed = [str(p) for p in (stack.project_ids or [])] if stack is not None else []
    serves = stack is not None and (not allowed or str(place.project_id) in allowed)
    if not (serves and visible(stack)):
        raise NotFoundError("no such stack for that project")


def delete_deployment(repo, context, deployment_id: str, guard, forget_schedules) -> str:
    """The record and its schedules; the infrastructure stays (POST .../destroys first)."""
    row = found(repo, deployment_id)
    require(context, "deployments:destroy", row.project_id, row.environment_id)
    guard(row)
    forget_schedules(row.id)
    repo.delete(row)
    return row.name


def approve(repo, context, deployment_id: str, approve_it: bool) -> DeploymentOut:
    row = found(repo, deployment_id)
    require(context, "deployments:approve", row.project_id, row.environment_id)
    row.approved = approve_it
    row.approved_by = context.principal.username if approve_it else None
    repo.save()
    return out(repo, row)


# DeploymentUpdate field -> Deploy column
_COLUMNS = {
    "branch": "stack_branch",
    "tfvar_file": "tfvar_file",
    "project_path": "project_path",
    "tags": "tags",
    "tf_version": "tf_version",
    "webhook_url": "webhook_url",
}


def update_deployment(repo, context, deployment_id: str, data, check_variables, guard):
    """check_variables(row, variables): the form's rules, unchanged secrets restored."""
    row = found(repo, deployment_id)
    require(context, "deployments:write", row.project_id, row.environment_id)
    guard(row)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("variables") is not None:
        row.variables = check_variables(row, changes["variables"])
    for field, column in _COLUMNS.items():
        if field in changes:
            setattr(row, column, changes[field])
    row.updated_at = utc_now()
    repo.save()
    return out(repo, row)


def protect(repo, context, deployment_id: str, protected: bool) -> DeploymentOut:
    row = found(repo, deployment_id)
    require(context, "deployments:write", row.project_id, row.environment_id)
    row.protected = protected
    repo.save()
    return out(repo, row)


def require_approval(repo, context, deployment_id: str, requires: bool) -> DeploymentOut:
    """Turning it on resets the approval; lifting it is an approver's call, as on stacks."""
    row = found(repo, deployment_id)
    permission = "deployments:write" if requires else "deployments:approve"
    require(context, permission, row.project_id, row.environment_id)
    row.requires_approval = requires
    if requires:
        row.approved, row.approved_by = False, None
    repo.save()
    return out(repo, row)
