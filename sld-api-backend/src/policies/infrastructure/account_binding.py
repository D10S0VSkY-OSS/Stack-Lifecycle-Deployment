# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The cloud account a policy runs against must be bound to the policy's project.

`account_id` is the v1 id of a binding (what the worker resolves). It must exist in
the policy's workspace (else 404) and serve its project: bound to that very project,
or opted in for every project (else 409 NO_CLOUD_ACCOUNT), as deployments match them.
"""

from sqlalchemy.orm import Session

from src.cloud_accounts.domain.bindings import NoCloudAccountError
from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow
from src.shared_kernel.domain.errors import NotFoundError


def check_bound(db: Session, workspace_id, provider: str, account_id: int, project_id) -> None:
    binding = (
        db.query(CloudAccountBindingRow)
        .filter(
            CloudAccountBindingRow.workspace_id == workspace_id,
            CloudAccountBindingRow.provider == provider,
            CloudAccountBindingRow.legacy_id == account_id,
        )
        .first()
    )
    if binding is None:
        raise NotFoundError("no such cloud account")
    if not (binding.all_projects or binding.project_id == project_id):
        raise NoCloudAccountError("this cloud account is not bound to the policy's project")
