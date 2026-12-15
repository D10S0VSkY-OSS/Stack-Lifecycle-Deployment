# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/platform/settings of /api/v2: the platform's app settings. Secrets are masked in
responses, and a masked value sent back on update preserves the stored secret."""

from fastapi import APIRouter, HTTPException

from src.appsettings.infrastructure import repositories as settings
from src.platform_admin.application.settings_dto import (
    PlatformSettingOut,
    PlatformSettingsOut,
    PlatformSettingsUpdate,
    PlatformSettingsUpdated,
)
from src.platform_admin.infrastructure.http.gate import PlatformAdmin
from src.shared_kernel.domain.errors import ValidationFailedError
from src.shared_kernel.infrastructure.http import error_responses
from src.users.infrastructure import repositories as crud_users

router = APIRouter(
    prefix="/platform/settings", tags=["Platform"], responses=error_responses(401, 403, 503)
)
KNOWN = frozenset(item["key"] for item in settings.CATALOG)
MASK = "***"


def _require_master(admin: PlatformAdmin) -> None:
    if not crud_users.is_global_v1_master(admin.db, admin.user):
        raise HTTPException(status_code=403, detail="Not enough permissions")


def _shown(item: dict, stored: str | None) -> PlatformSettingOut:
    raw = stored or ""
    return PlatformSettingOut(
        key=item["key"],
        category=item["category"],
        label=item["label"],
        secret=item["secret"],
        has_value=bool(raw),
        value=MASK if item["secret"] and raw else raw,
    )


@router.get("", operation_id="get_platform_settings", summary="Platform settings, secrets masked")
async def get_settings(admin: PlatformAdmin) -> PlatformSettingsOut:
    _require_master(admin)
    stored = settings.get_all(admin.db)
    return PlatformSettingsOut(items=[_shown(c, stored.get(c["key"])) for c in settings.CATALOG])


@router.put(
    "",
    operation_id="update_platform_settings",
    summary="Change platform settings; `***` keeps a stored secret",
    responses=error_responses(422),
)
async def update_settings(
    data: PlatformSettingsUpdate, admin: PlatformAdmin
) -> PlatformSettingsUpdated:
    unknown = sorted(set(data.values) - KNOWN)
    if unknown:
        raise ValidationFailedError(f"unknown settings: {unknown}", "UNKNOWN_SETTING")
    _require_master(admin)
    kept = {key: value for key, value in data.values.items() if value != MASK}
    settings.upsert_many(admin.db, kept)
    return PlatformSettingsUpdated(updated=sorted(kept))
