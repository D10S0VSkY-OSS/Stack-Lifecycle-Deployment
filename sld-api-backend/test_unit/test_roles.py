# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Pending-user role vocabulary and helper.

A self-registered user (e.g. via SSO) is created with role ["pending"] and no
squad, and must be denied master/superuser until an admin grants a real role.
"""

from types import SimpleNamespace

from src.users.domain.users import PENDING_ROLE, SUPPORTED_ROLES
from src.users.infrastructure import repositories as crud_users


def test_pending_is_a_supported_role():
    assert PENDING_ROLE == "pending"
    assert "pending" in SUPPORTED_ROLES
    # the original roles are preserved
    for role in ("owner", "admin", "developer", "service"):
        assert role in SUPPORTED_ROLES


def test_is_pending_true_for_pending_user():
    user = SimpleNamespace(role=["pending"])
    assert crud_users.is_pending(None, user) is True


def test_pending_user_is_not_master_or_superuser():
    user = SimpleNamespace(role=["pending"])
    assert crud_users.is_master(None, user) is False
    assert crud_users.is_superuser(None, user) is False
