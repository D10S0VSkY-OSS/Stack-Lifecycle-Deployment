# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The two credentials one assistant turn hands to MCP: its workspace's and the user's."""

from sqlalchemy.orm import Session

from src.assistant.domain.model import McpPass
from src.assistant.infrastructure import workspace_credentials
from src.assistant.infrastructure.delegation import delegation_key, mint
from src.identity.domain.scope import request_scope
from src.identity.infrastructure.authz.member_access import MemberAccess
from src.identity.infrastructure.v1_access import _policy, bound_workspace
from src.shared_kernel.domain.locale import effective_locale
from src.tenancy.domain.project_term import ProjectTerm, term_of
from src.tenancy.infrastructure.models import WorkspaceRow

READ = "deployments:read"


def mcp_pass(db: Session, user, browser: str | None = None) -> McpPass | None:
    """None when the request has no workspace, no credential or no delegation key:
    the turn then has no per-workspace pass (SaaS refuses it, see the gateway)."""
    workspace_id, policy, key = bound_workspace(db), _policy(db), delegation_key()
    if workspace_id is None or policy is None or not key:
        return None
    bearer = workspace_credentials.bearer(db.connection(), workspace_id)
    if bearer is None:
        return None
    workspace = db.get(WorkspaceRow, workspace_id)
    term = _term(workspace)
    return McpPass(
        authorization=bearer,
        delegation=delegation_for(policy, workspace_id, user.id),
        workspace=workspace.slug if workspace else "",
        project_term=(term.singular, term.plural),
        term_key=term.key,
        locale=effective_locale(
            getattr(user, "locale", None), getattr(workspace, "locale", None), browser
        ),
    )


def _term(workspace: WorkspaceRow | None) -> ProjectTerm:
    if workspace is None:
        return term_of(None)
    return term_of(
        workspace.project_term,
        workspace.project_term_singular,
        workspace.project_term_plural,
        workspace.project_term_gender,
    )


def _words(workspace: WorkspaceRow | None) -> tuple[str, str]:
    found = _term(workspace)
    return found.singular, found.plural


def delegation_for(policy, workspace_id, user_id: int) -> str:
    """The user's signed delegation: the projects and environments they may read now."""
    access = MemberAccess(policy, user_id)
    if access.allows(READ, request_scope(workspace_id)):
        return mint(delegation_key(), user_id, workspace_id, None)
    projects, places = access.projects_with(READ), access.places_with(READ)
    return mint(delegation_key(), user_id, workspace_id, projects, places)
