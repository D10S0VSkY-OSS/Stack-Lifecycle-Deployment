# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /invitations. The token is shown once, at creation."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from src.shared_kernel.domain.clock import utc_iso, utc_now


class InvitationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    email: EmailStr
    role: str = Field(max_length=64, description="role id or key")
    project: str | None = Field(default=None, max_length=64, description="project id or slug")
    environment: str | None = Field(
        default=None, max_length=64, description="environment id; only that one is granted"
    )


class InvitationOut(BaseModel):
    id: str
    email: str
    role_id: str
    project_id: str | None
    environment_id: str | None
    status: str  # pending, accepted or expired
    expires_at: str
    created_at: str

    @classmethod
    def of(cls, row) -> InvitationOut:
        expired = row.accepted_at is None and row.expires_at <= utc_now()
        status = "accepted" if row.accepted_at else "expired" if expired else "pending"
        return cls(
            id=str(row.id),
            email=row.email,
            role_id=str(row.role_id),
            project_id=str(row.project_id) if row.project_id else None,
            environment_id=str(row.environment_id) if row.environment_id else None,
            status=status,
            expires_at=utc_iso(row.expires_at),
            created_at=utc_iso(row.created_at),
        )


class InvitationCreated(BaseModel):
    invitation: InvitationOut
    token: str = Field(
        description="shown once; the invitee posts it to /invitations/{token}/accept"
    )


class AcceptedOut(BaseModel):
    workspace_id: str
    workspace_slug: str


class InvitationPreview(BaseModel):
    """What the invitee sees before choosing to accept: nothing else is revealed."""

    workspace_name: str
    inviter: str
    role: str
    expires_at: str
