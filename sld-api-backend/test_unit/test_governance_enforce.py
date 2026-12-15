# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A schedule of an enforcing policy needs governance:enforce from its owner, like v2."""

import pytest

from src.policies.infrastructure.models import Policy
from src.scheduler.infrastructure import runner
from src.scheduler.infrastructure.models import Schedule
from src.users.infrastructure.models import User


class Grants:
    """A Casbin policy granting a fixed set of permissions everywhere; no masters."""

    def __init__(self, permissions: set[str]):
        self.permissions, self.workspace_id = permissions, None
        self.owners, self.role_keys = set(), {}

    def allows(self, _user_id, _scope, permission):
        return permission in self.permissions


BASE = {"governance:read", "governance:write", "governance:run", "scans:run", "scans:read"}


@pytest.fixture
def user(v1_db):
    row = User(
        username="sec",
        fullname="s",
        email="s@t",
        password="x",
        is_active=True,
        squad=["team"],
        role=["devops"],
    )
    v1_db.add(row)
    v1_db.commit()
    return row


def _schedule_on(db, user, mode):
    policy = Policy(name=f"p-{mode}", template_key="aws-open-ssh-rdp", squad="team", mode=mode)
    db.add(policy)
    db.commit()
    return Schedule(
        target_kind="policy",
        target_id=policy.id,
        action="custodian",
        squad="team",
        cron="0 3 * * *",
        created_by=user.id,
    )


def test_a_schedule_of_an_enforcing_policy_needs_its_owner_to_enforce(v1_db, user):
    enforcing = _schedule_on(v1_db, user, "enforce")
    with pytest.raises(runner.ScheduleRefused, match="governance:enforce"):
        runner.check_permission(v1_db, enforcing, Grants(BASE), user.id)
    assert runner.check_permission(v1_db, enforcing, Grants(BASE | {"governance:enforce"}), user.id)
    detecting = _schedule_on(v1_db, user, "detect")
    assert runner.check_permission(v1_db, detecting, Grants(BASE), user.id)


def test_an_existing_v1_master_role_gains_governance_enforce(sqlite_db):
    import uuid

    from src.identity.domain.legacy_roles import V1_MASTER
    from src.identity.infrastructure.models import WorkspaceRoleRow
    from src.identity.infrastructure.role_rows import refresh_v1_master
    from src.tenancy.infrastructure.models import WorkspaceRow

    workspace = WorkspaceRow(id=uuid.uuid4(), slug="d", name="d")
    sqlite_db.add(workspace)
    sqlite_db.add(
        WorkspaceRoleRow(workspace_id=workspace.id, key=V1_MASTER, name="m", permissions=["a:b"])
    )
    sqlite_db.commit()
    refresh_v1_master(sqlite_db.connection())
    sqlite_db.commit()
    role = sqlite_db.query(WorkspaceRoleRow).filter_by(key=V1_MASTER).one()
    sqlite_db.refresh(role)
    assert "governance:enforce" in role.permissions and "a:b" in role.permissions
