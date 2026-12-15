# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Cloud account use cases inside the request's workspace."""

import uuid
from collections.abc import Callable

from src.cloud_accounts.application.checks import queue_check, settle
from src.cloud_accounts.application.dto import (
    AccountCreate,
    AccountOut,
    AccountUpdate,
    BindingIn,
    CheckOut,
)
from src.cloud_accounts.application.ports import CheckQueue, CloudAccounts, Clouds
from src.cloud_accounts.application.views import account_out
from src.cloud_accounts.domain.providers import (
    KEYLESS,
    UNCHECKED,
    checked_credentials,
    checked_settings,
    checked_variables,
    spec_of,
    uses_pod_role,
)
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationFailedError,
)
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.tenancy.application.ports import Places


def _found(repo: CloudAccounts, ref: str):
    row = repo.find(ref)
    if row is None:
        raise NotFoundError("cloud account not found")
    return row


def _out(repo: CloudAccounts, row, sees: Sees | None = None) -> AccountOut:
    bindings = [b for b in repo.bindings_of(row.id) if sees is None or sees(b)]
    return account_out(row, bindings, repo.secrets_of(row))


# Whether the caller may see a binding's scope; None: the whole workspace (every binding).
Sees = Callable[[object], bool]


def visible_accounts(repo: CloudAccounts, sees: Sees | None) -> set[uuid.UUID] | None:
    """Accounts with at least one binding the caller may see; None: every account."""
    if sees is None:
        return None
    return {b.account_id for b in repo.all_bindings() if sees(b)}


def _scope(projects: Places, environments: Places, binding: BindingIn):
    """(project id, environment id, all projects); refs of another workspace: not found."""
    project = projects.find(binding.project) if binding.project else None
    environment = environments.find(binding.environment) if binding.environment else None
    if (binding.project and project is None) or (binding.environment and environment is None):
        raise NotFoundError("project or environment not found")
    environment_id = environment.id if environment else None
    return (project.id if project else None, environment_id, binding.all_projects)


def _checked_mode(clouds: Clouds, spec, mode: str, settings: dict, credentials: dict) -> None:
    if mode == KEYLESS and not spec.keyless:
        raise ValidationFailedError(f"{spec.key} has no keyless mode", "MODE_NOT_SUPPORTED")
    if mode == KEYLESS and not clouds.keyless:
        raise ValidationFailedError("keyless needs SLD_OIDC_ISSUER_URL", "KEYLESS_DISABLED")
    if mode == KEYLESS and (credentials or not settings.get("role_arn")):
        raise ValidationFailedError("keyless takes a role_arn and no keys", "SETTINGS_INVALID")
    if mode != KEYLESS and not spec.complete(settings, credentials):
        raise ValidationFailedError("the account needs its credentials", "CREDENTIALS_REQUIRED")


def _checked_pod_role(repo: CloudAccounts, row_or_data, settings, credentials) -> None:
    provider, mode = row_or_data.provider, row_or_data.mode
    if uses_pod_role(provider, mode, settings, credentials) and not repo.pod_role_allowed():
        raise ForbiddenError(
            "the worker's pod role is the platform's; the operator must allow this workspace",
            "POD_ROLE_NOT_ALLOWED",
        )


def list_accounts(
    repo: CloudAccounts, request: PageRequest, checks: CheckQueue, sees: Sees | None = None
) -> PageOut[AccountOut]:
    only = visible_accounts(repo, sees)
    page = Page.of(repo.page(request, only), request, key_of=lambda row: row.name)
    for row in page.items:
        settle(repo, row, checks)
    items = [_out(repo, row, sees) for row in page.items]
    return PageOut[AccountOut](items=items, next_cursor=page.next_cursor)


def create_account(
    repo: CloudAccounts, scopes, clouds: Clouds, checks: CheckQueue, data: AccountCreate, user_id
) -> AccountOut:
    spec = spec_of(data.provider)
    settings = checked_settings(spec, data.settings)
    credentials = spec.normalize(checked_credentials(spec, data.credentials))
    _checked_mode(clouds, spec, data.mode, settings, credentials)
    clouds.check_destination(spec.key, settings)
    _checked_pod_role(repo, data, settings, credentials)
    if repo.name_taken(data.name):
        raise ConflictError("an account with that name exists", "ACCOUNT_EXISTS")
    row = repo.create(
        credentials,
        checked_variables(data.variables),
        provider=data.provider,
        name=data.name,
        mode=data.mode,
        region=data.region,
        settings=settings,
        status=UNCHECKED,
        created_by=user_id,
        created_at=utc_now(),
    )
    _bind_pairs(repo, row, {_scope(*scopes, b) for b in data.bindings})
    queue_check(row, checks, clouds)
    repo.commit()
    return _out(repo, row)


def get_account(
    repo: CloudAccounts, ref: str, checks: CheckQueue, sees: Sees | None = None
) -> AccountOut:
    row = _found(repo, ref)
    only = visible_accounts(repo, sees)
    if only is not None and row.id not in only:
        raise NotFoundError("cloud account not found")  # the same answer as a missing one
    settle(repo, row, checks)
    return _out(repo, row, sees)


def update_account(
    repo: CloudAccounts, clouds: Clouds, checks: CheckQueue, ref: str, data: AccountUpdate
) -> AccountOut:
    row = _found(repo, ref)
    spec = spec_of(row.provider)
    if data.name and data.name != row.name and repo.name_taken(data.name, but=row.id):
        raise ConflictError("an account with that name exists", "ACCOUNT_EXISTS")
    credentials, variables = repo.secrets_of(row)
    sent = spec.normalize(checked_credentials(spec, data.credentials or {}))
    credentials = credentials | sent
    settings = row.settings if data.settings is None else checked_settings(spec, data.settings)
    secrets_sent = all(sent.get(k) for k in spec.credentials if k not in spec.hinted)
    moved = any(settings.get(k) != row.settings.get(k) for k in spec.destination)
    if moved and not secrets_sent:
        # A stored token goes only where it was meant for.
        raise ValidationFailedError(
            "a new destination needs the credentials again", "TOKEN_REQUIRED"
        )
    _checked_mode(clouds, spec, row.mode, settings, credentials)
    if data.settings is not None:
        clouds.check_destination(spec.key, settings)
    _checked_pod_role(repo, row, settings, credentials)
    variables = variables if data.variables is None else checked_variables(data.variables)
    row.name, row.region = data.name or row.name, data.region or row.region
    row.settings = settings
    repo.store_secrets(row, credentials, variables)
    row.updated_at = utc_now()
    if sent or data.settings is not None or data.region:
        queue_check(row, checks, clouds)
    repo.commit()
    return _out(repo, row)


def delete_account(repo: CloudAccounts, ref: str) -> None:
    row = _found(repo, ref)
    if any(repo.used_by_deployments(b) for b in repo.bindings_of(row.id)):
        raise ConflictError("deployments use this account", "ACCOUNT_IN_USE")
    repo.delete(row)
    repo.commit()


def _bind_pairs(repo: CloudAccounts, row, pairs) -> None:
    for scope in pairs:
        if repo.scope_taken(row.provider, scope, but=row.id):
            raise ConflictError(f"another {row.provider} account has that scope", "BINDING_TAKEN")
        repo.bind(row, scope)


def put_bindings(repo: CloudAccounts, scopes, ref: str, bindings: list[BindingIn]) -> AccountOut:
    """Replace the account's bindings; one still used by deployments cannot go. A v1
    squad "*" binding (no project, no opt-in) cannot be written in v2: it is kept."""
    row = _found(repo, ref)
    wanted = {_scope(*scopes, b) for b in bindings}
    current = {
        (b.project_id, b.environment_id, b.all_projects): b
        for b in repo.bindings_of(row.id)
        if b.project_id is not None or b.all_projects
    }
    for key in set(current) - wanted:
        if repo.used_by_deployments(current[key]):
            raise ConflictError("deployments use a binding being removed", "ACCOUNT_IN_USE")
        repo.unbind(current[key])
    _bind_pairs(repo, row, wanted - set(current))
    repo.commit()
    return _out(repo, row)


def request_check(repo: CloudAccounts, clouds: Clouds, checks: CheckQueue, ref: str) -> CheckOut:
    row = _found(repo, ref)
    queue_check(row, checks, clouds)
    repo.commit()
    return CheckOut(account_id=str(row.id), status=row.status)
