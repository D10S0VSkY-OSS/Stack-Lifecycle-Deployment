# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Use cases of /workspaces/{ws}/governance (v2): Custodian policies and their runs.

Every check is at the policy's project. Enforce mode acts on cloud resources, so
choosing it or running it also needs the permission standing for the template's
capability (v1's min_capability) at that project.
"""

import json

from src.policies.application.dto import (
    GovernancePolicyCreate,
    GovernancePolicyOut,
    GovernancePolicyUpdate,
    PolicyRunOut,
)
from src.policies.application.templates import get_template
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import ValidationFailedError
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.tenancy.application.guards import found, require

# v1 capability a template asks for enforce mode -> the v2 permission standing for it.
ENFORCE_PERMISSION = {"manage_billing": "budgets:write", "manage_security": "governance:enforce"}
# A change to any of these on an enforcing policy is asked again, as choosing enforce is.
ENFORCE_INPUTS = frozenset({"mode", "params", "region", "enabled"})


def _template(key: str) -> dict:
    template = get_template(key)
    if template is None:
        raise ValidationFailedError("unknown policy template", "UNKNOWN_TEMPLATE")
    return template


def enforce_permission(template: dict) -> str:
    """What enforcing template needs, in v1, v2 and schedules alike."""
    if not template.get("supports_enforce"):
        raise ValidationFailedError("this template only detects", "DETECT_ONLY")
    return ENFORCE_PERMISSION.get(template.get("min_capability"), "workspace:manage")


def check_enforce(context, template: dict, project_id) -> None:
    require(context, enforce_permission(template), project_id)


def list_policies(repo, request: PageRequest) -> PageOut[GovernancePolicyOut]:
    page = Page.of(repo.newest_first(request.cursor, request.limit), request, lambda r: str(r.id))
    latest = repo.latest_runs([r.id for r in page.items])
    items = [GovernancePolicyOut.of(r, latest.get(r.id)) for r in page.items]
    return PageOut[GovernancePolicyOut](items=items, next_cursor=page.next_cursor)


def get_policy(repo, policy_id: str) -> GovernancePolicyOut:
    row = found(repo, policy_id, "policy")
    return GovernancePolicyOut.of(row, repo.latest_runs([row.id]).get(row.id))


def create_policy(
    repo, context, place, account_of, data: GovernancePolicyCreate
) -> GovernancePolicyOut:
    """account_of(provider, account id, project id): 404 or 409 unless bound there."""
    project_id, squad = place
    require(context, "governance:write", project_id)
    template = _template(data.template_key)
    if template["provider"] != data.provider:  # an AWS policy never runs on a GCP account
        raise ValidationFailedError(
            f"template {data.template_key} is for {template['provider']}", "PROVIDER_MISMATCH"
        )
    if data.mode == "enforce":
        check_enforce(context, template, project_id)
    if data.account_id is not None:
        account_of(data.provider, data.account_id, project_id)
    fields = data.model_dump(exclude={"project", "params"})
    row = repo.create(
        **fields,
        params=json.dumps(data.params),
        squad=squad,
        project_id=project_id,
        created_by=context.principal.username,
        created_at=utc_now(),
    )
    return GovernancePolicyOut.of(row)


def update_policy(repo, context, policy_id: str, data: GovernancePolicyUpdate):
    row = found(repo, policy_id, "policy")
    require(context, "governance:write", row.project_id)
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    enforcing = changes.get("mode", row.mode) == "enforce"
    if enforcing and ENFORCE_INPUTS & changes.keys():
        check_enforce(context, _template(row.template_key), row.project_id)
    if "params" in changes:
        changes["params"] = json.dumps(changes["params"])
    for field, value in changes.items():
        setattr(row, field, value)
    row.updated_at = utc_now()
    repo.save()
    return get_policy(repo, policy_id)


def delete_policy(repo, context, policy_id: str) -> None:
    row = found(repo, policy_id, "policy")
    require(context, "governance:write", row.project_id)
    repo.delete(row)


def runnable(repo, context, policy_id: str, account_of):
    """The policy, once the caller may run it as saved (enforce and account re-checked)."""
    row = found(repo, policy_id, "policy")
    require(context, "governance:run", row.project_id)
    if row.mode == "enforce":
        check_enforce(context, _template(row.template_key), row.project_id)
    if not row.account_id:
        raise ValidationFailedError("the policy has no cloud account to run against", "NO_ACCOUNT")
    account_of(row.provider, row.account_id, row.project_id)
    return row


def list_runs(repo, runs, policy_id: str, request: PageRequest) -> PageOut[PolicyRunOut]:
    row = found(repo, policy_id, "policy")
    rows = runs.of_policy(row.id, request.cursor, request.limit)
    page = Page.of(rows, request, key_of=lambda r: str(r.id))
    return PageOut[PolicyRunOut](
        items=[PolicyRunOut.of(r) for r in page.items], next_cursor=page.next_cursor
    )
