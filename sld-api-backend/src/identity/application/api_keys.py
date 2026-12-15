# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workspace API keys: minted for the caller, optionally capped to a role, shown once.

A key acts as its user, never more than its role. Only the key's own user sees a new
secret (mint, rotate): an admin may revoke anyone's key but never impersonate them.
"""

from src.identity.application.api_key_dto import ApiKeyCreate, ApiKeyCreated, ApiKeyOut
from src.identity.application.ports import ApiKeys, Roles
from src.identity.application.roles import assignable_role
from src.identity.domain.access_rules import assert_can_grant
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.errors import ConflictError, ForbiddenError, NotFoundError
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.tenancy.domain.workspace import WorkspaceContext


def _a_person(context: WorkspaceContext) -> None:
    if context.principal.via_api_key:
        raise ForbiddenError("API keys cannot mint or rotate keys", "API_KEY_NOT_ALLOWED")


def _found(keys: ApiKeys, ref: str):
    row = keys.find(ref)
    if row is None:
        raise NotFoundError("API key not found")
    return row


def list_keys(keys: ApiKeys, request: PageRequest) -> PageOut[ApiKeyOut]:
    page = Page.of(keys.page(request), request, key_of=lambda row: str(row.id))
    return PageOut[ApiKeyOut](
        items=[ApiKeyOut.of(r) for r in page.items], next_cursor=page.next_cursor
    )


def mint_key(
    keys: ApiKeys, roles: Roles, context: WorkspaceContext, data: ApiKeyCreate
) -> ApiKeyCreated:
    _a_person(context)
    role = assignable_role(roles, data.role) if data.role else None
    if role is not None:  # a key works workspace-wide: the caller must hold it all there
        assert_can_grant(set(role.permissions or []), context.holds_over)
    row, secret = keys.mint(context.principal.user_id, data.name, role.id if role else None)
    return ApiKeyCreated(key=ApiKeyOut.of(row), secret=secret)


def get_key(keys: ApiKeys, ref: str) -> ApiKeyOut:
    return ApiKeyOut.of(_found(keys, ref))


def rotate_key(keys: ApiKeys, context: WorkspaceContext, ref: str) -> ApiKeyCreated:
    row = _found(keys, ref)
    _a_person(context)
    if row.user_id != context.principal.user_id:
        raise ForbiddenError("only the key's own user can rotate it", "NOT_YOUR_KEY")
    if row.revoked:
        raise ConflictError("the key is revoked", "KEY_REVOKED")
    secret = keys.rotate(row)
    return ApiKeyCreated(key=ApiKeyOut.of(row), secret=secret)


def revoke_key(keys: ApiKeys, ref: str) -> None:
    keys.revoke(_found(keys, ref))
