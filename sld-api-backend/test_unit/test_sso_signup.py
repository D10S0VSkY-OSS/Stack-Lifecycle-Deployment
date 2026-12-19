# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""SLD_SSO_SIGNUP=false: SSO signs in existing accounts only, never creates one."""

import pytest

from src.identity.domain.sso import SsoIdentity, SsoRefusedError
from src.identity.infrastructure.sql_sso_accounts import SqlSsoAccounts
from src.users.infrastructure.models import User


def _identity(email):
    return SsoIdentity("google", f"sub-{email}", email, "Someone", email_verified=True)


def test_with_signup_off_a_stranger_is_refused_and_nothing_is_created(sqlite_db):
    before = sqlite_db.query(User).count()
    with pytest.raises(SsoRefusedError):
        SqlSsoAccounts(sqlite_db, signup=False).sign_in(_identity("stranger@example.com"))
    assert sqlite_db.query(User).count() == before


def test_with_signup_off_an_existing_account_still_signs_in(sqlite_db, make_user):
    user, _ = make_user("alice")
    found = SqlSsoAccounts(sqlite_db, signup=False).sign_in(_identity("alice@example.com"))
    assert found == user.id


def test_signup_on_keeps_creating_a_pending_user(sqlite_db):
    new_id = SqlSsoAccounts(sqlite_db).sign_in(_identity("newcomer@example.com"))
    assert sqlite_db.get(User, new_id).role == ["pending"]


def test_sso_signup_is_off_unless_the_operator_turns_it_on(monkeypatch):
    from src.identity.infrastructure.oauth.providers import SsoSettings

    monkeypatch.delenv("SLD_SSO_SIGNUP", raising=False)
    assert SsoSettings().signup is False
