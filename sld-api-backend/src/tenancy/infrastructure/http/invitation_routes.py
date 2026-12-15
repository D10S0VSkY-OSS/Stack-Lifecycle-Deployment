# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/invitations and /invitations/{token}[/accept] of /api/v2."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response, status

from src.identity.infrastructure.http.dependencies import CurrentPrincipal
from src.identity.infrastructure.sql_roles import SqlRoles
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.application import invitations as use_cases
from src.tenancy.application.invitation_dto import (
    AcceptedOut,
    InvitationCreate,
    InvitationCreated,
    InvitationOut,
    InvitationPreview,
)
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import Decider, Workspaces, requires
from src.tenancy.infrastructure.sql_invitations import SqlInvitationInbox, SqlInvitations
from src.tenancy.infrastructure.sql_projects import SqlEnvironments, SqlProjects

router = APIRouter(tags=["Invitations"], responses=error_responses(401, 403, 404, 503))

InvitationRef = Annotated[str, Path(max_length=64, description="invitation id")]
TokenRef = Annotated[str, Path(max_length=100, description="the token shown at creation")]
Reader = Annotated[WorkspaceContext, requires("members:read")]
Writer = Annotated[WorkspaceContext, requires("members:write")]


def _inbox(db: DbSession) -> SqlInvitationInbox:
    return SqlInvitationInbox(db)


Inbox = Annotated[SqlInvitationInbox, Depends(_inbox)]


@router.get("/workspaces/{ws}/invitations", operation_id="list_invitations", summary="Invitations")
def list_invitations(
    context: Reader, db: DbSession, page: Annotated[PageQuery, Query()]
) -> PageOut[InvitationOut]:
    return use_cases.list_invitations(SqlInvitations(db, context.workspace_id), page.request())


@router.post(
    "/workspaces/{ws}/invitations",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_invitation",
    summary="Invite an email to a role; the token is shown once",
    responses=error_responses(409, 422),
)
def create_invitation(
    data: InvitationCreate, context: Writer, db: DbSession, request: Request, response: Response
) -> InvitationCreated:
    ws = context.workspace_id
    places = (SqlProjects(db, ws), SqlEnvironments(db, ws))
    created = use_cases.create_invitation(
        SqlInvitations(db, ws), SqlRoles(db, ws), places, context, data
    )
    url = request.url_for("list_invitations", ws=request.path_params["ws"])
    response.headers["Location"] = str(url)
    return created


@router.delete(
    "/workspaces/{ws}/invitations/{invitation}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_invitation",
    summary="Revoke a pending invitation",
    responses=error_responses(409),
)
def delete_invitation(invitation: InvitationRef, context: Writer, db: DbSession) -> None:
    use_cases.revoke_invitation(SqlInvitations(db, context.workspace_id), invitation)


@router.get(
    "/invitations/{token}",
    operation_id="preview_invitation",
    summary="Whose workspace an invitation is for (only the invited, signed-in user)",
    responses=error_responses(409),
)
def preview_invitation(
    token: TokenRef, principal: CurrentPrincipal, repo: Workspaces, inbox: Inbox
) -> InvitationPreview:
    return use_cases.preview_invitation(inbox, repo, principal, token)


@router.post(
    "/invitations/{token}/accept",
    operation_id="accept_invitation",
    summary="Join the workspace the invitation is for (signed in with the invited email)",
    responses=error_responses(409),
)
def accept_invitation(
    token: TokenRef,
    principal: CurrentPrincipal,
    repo: Workspaces,
    inbox: Inbox,
    decider: Decider,
) -> AcceptedOut:
    return use_cases.accept_invitation(inbox, repo, principal, token, decider.invalidate)
