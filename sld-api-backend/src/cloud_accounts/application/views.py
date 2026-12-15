# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""An account as a response: settings as stored, credentials as masked hints only."""

from src.cloud_accounts.application.dto import AccountOut, BindingOut, iso_or_none
from src.cloud_accounts.domain.providers import hints_of, spec_of


def _id(value) -> str | None:
    return str(value) if value else None


def binding_out(row) -> BindingOut:
    return BindingOut(
        project_id=_id(row.project_id),
        all_projects=row.all_projects,
        environment_id=_id(row.environment_id),
        legacy_id=row.legacy_id,
    )


def account_out(row, bindings: list, secrets: tuple[dict, dict]) -> AccountOut:
    credentials, variables = secrets
    return AccountOut(
        id=str(row.id),
        provider=row.provider,
        name=row.name,
        mode=row.mode,
        region=row.region,
        settings=row.settings or {},
        credential_hints=hints_of(spec_of(row.provider), credentials),
        variable_names=sorted(variables),
        has_secret=bool(credentials or variables),
        status=row.status,
        reason=row.reason,
        checked_at=iso_or_none(row.checked_at),
        bindings=[binding_out(b) for b in bindings],
        created_at=iso_or_none(row.created_at) or "",
    )
