# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Who may use /api/v2/platform: the platform admin.

Until `users.is_platform_admin` exists, a platform admin is an owner of the `default`
workspace or a holder of the v1 master role there (`is_global_v1_master`), the same
rule v1 applied to the user, role and settings catalogues. Platform rows are global,
so the session is bound to `default` and the v1 checks run unchanged on it. A session
only: an API key never acts on platform rows. Fails closed: no `default` is 403,
authorization down is 503.
"""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from src.identity.infrastructure import v1_access
from src.identity.infrastructure.http.dependencies import CurrentPrincipal
from src.shared_kernel.domain.errors import ForbiddenError
from src.shared_kernel.infrastructure.http import DbSession
from src.tenancy.infrastructure.legacy_rows import default_workspace_id
from src.tenancy.infrastructure.v1_scope import bind_workspace
from src.users.infrastructure.models import User

DENIED = "PLATFORM_ADMIN_REQUIRED"


@dataclass(frozen=True)
class PlatformCaller:
    """The admin's v1 row and a session bound to `default`, as v1 checks expect."""

    user: User
    db: Session


def _refuse() -> ForbiddenError:
    return ForbiddenError("only a platform admin may do this", DENIED)


def platform_admin(principal: CurrentPrincipal, db: DbSession, request: Request) -> PlatformCaller:
    if principal.via_api_key:
        raise _refuse()
    workspace_id = default_workspace_id(db.connection())
    user = db.get(User, principal.user_id)
    if workspace_id is None or user is None:
        raise _refuse()
    v1_access.attach(db, request.app.state.access)
    bind_workspace(db, workspace_id)  # and RLS: rows of default only
    if not v1_access.is_global_v1_master(db, user):
        raise _refuse()
    return PlatformCaller(user, db)


PlatformAdmin = Annotated[PlatformCaller, Depends(platform_admin)]
