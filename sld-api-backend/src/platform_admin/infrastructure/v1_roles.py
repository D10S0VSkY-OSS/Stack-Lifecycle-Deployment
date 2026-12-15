# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Role catalogue writes of /api/v2/platform, through the v1 bodies: owner-only, known
capabilities, reserved keys (system, retired, `pending`), the catalogue lock and the
Casbin resync. v2 is stricter: system roles are read-only (409)."""

from sqlalchemy.orm import Session

from src.platform_admin.infrastructure.http.gate import PlatformCaller
from src.platform_admin.infrastructure.v1_users import v1_rules
from src.roles.domain.entities.roles import RoleCreate, RoleUpdate
from src.roles.infrastructure import repositories as catalogue
from src.roles.infrastructure import role_admin as v1_roles
from src.roles.infrastructure.models import Role
from src.shared_kernel.domain.errors import ConflictError, NotFoundError


def every_role(db: Session) -> list[Role]:
    catalogue.seed_builtin_roles(db)
    return catalogue.get_all_roles(db)


def find(db: Session, role_id: str) -> Role:
    row = catalogue.get_role_by_id(db, int(role_id)) if role_id.isdigit() else None
    if row is None:
        raise NotFoundError("role not found")
    return row


def custom(db: Session, role_id: str) -> Role:
    row = find(db, role_id)
    if row.builtin:
        raise ConflictError("system roles are read-only", "ROLE_BUILTIN")
    return row


async def create(caller: PlatformCaller, values: dict) -> Role:
    with v1_rules():
        return await v1_roles.create_role(RoleCreate(**values), caller.user, caller.db)


async def update(caller: PlatformCaller, role_id: str, values: dict) -> Role:
    row = custom(caller.db, role_id)
    with v1_rules():
        return await v1_roles.update_role(row.id, RoleUpdate(**values), caller.user, caller.db)


async def delete(caller: PlatformCaller, role_id: str) -> None:
    row = custom(caller.db, role_id)
    with v1_rules():
        await v1_roles.delete_role(row.id, caller.user, caller.db)
