# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Where a deployment runs when its variables do not say: the region of the cloud
account its binding picks, else the default of its stack's region variable.

Accounts, bindings and stacks are read once per request, never per deployment."""

from __future__ import annotations

import uuid
from collections import defaultdict
from functools import cached_property

from sqlalchemy.orm import Session

from src.cloud_accounts.domain.bindings import NoCloudAccountError, pick
from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow, CloudAccountRow
from src.dashboards.application.regions import REGION_KEYS
from src.stacks.infrastructure.models import Stack


def stack_default(var_json: object) -> str | None:
    """The default of the first region variable a stack declares (`variable.region`…)."""
    declared = var_json.get("variable") if isinstance(var_json, dict) else None
    if not isinstance(declared, dict):
        return None
    found = (declared.get(key) for key in REGION_KEYS)
    defaults = (v.get("default") for v in found if isinstance(v, dict))
    return next((d for d in defaults if isinstance(d, str)), None)


class SqlRegionSources:
    def __init__(self, db: Session, workspace_id: uuid.UUID) -> None:
        self._db = db
        self._workspace_id = workspace_id

    @cached_property
    def _bindings(self) -> dict[str, list[CloudAccountBindingRow]]:
        rows = self._db.query(CloudAccountBindingRow).filter(
            CloudAccountBindingRow.workspace_id == self._workspace_id
        )
        found: defaultdict[str, list[CloudAccountBindingRow]] = defaultdict(list)
        for row in rows:
            found[row.provider].append(row)
        return found

    @cached_property
    def _account_regions(self) -> dict[uuid.UUID, str | None]:
        rows = self._db.query(CloudAccountRow.id, CloudAccountRow.region).filter(
            CloudAccountRow.workspace_id == self._workspace_id
        )
        return dict(rows.all())

    @cached_property
    def _stack_defaults(self) -> dict[str, str | None]:
        rows = self._db.query(Stack.stack_name, Stack.var_json).filter(
            Stack.workspace_id == self._workspace_id
        )
        return {name: stack_default(var_json) for name, var_json in rows}

    def account_region(self, provider: str, project_id, environment_id) -> str | None:
        """The region of the account the deployment's binding picks; None without one."""
        try:
            binding = pick(self._bindings.get(provider, ()), project_id, environment_id)
        except NoCloudAccountError:
            return None
        return self._account_regions.get(binding.account_id)

    def stack_region(self, stack_name: str | None) -> str | None:
        return self._stack_defaults.get(stack_name or "")
