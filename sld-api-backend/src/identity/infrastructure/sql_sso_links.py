# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The external accounts a signed-in user links to their own, and unlinks.

Linking here never matches an email and never touches the password: the user proved
both the session and the external account, so (provider, subject) is all that counts.
"""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.identity.domain.sso import LinkedIdentity, SsoIdentity
from src.identity.infrastructure.sql_sso_accounts import password_is_usable
from src.identity.infrastructure.sso_models import SsoIdentityRow
from src.shared_kernel.domain.errors import ConflictError, NotFoundError
from src.users.infrastructure.models import User

EMAIL_MAX = 100


def _taken() -> ConflictError:
    return ConflictError("this account is linked to another user", "SSO_ALREADY_LINKED")


class SqlSsoLinks:
    def __init__(self, db: Session) -> None:
        self._db = db

    def link(self, user_id: int, identity: SsoIdentity) -> None:
        held = (
            self._db.query(SsoIdentityRow)
            .filter_by(provider=identity.provider, subject=identity.subject)
            .one_or_none()
        )
        if held is not None and held.user_id != user_id:
            raise _taken()
        if held is not None:
            return  # already this user's
        row = SsoIdentityRow(
            provider=identity.provider, subject=identity.subject,
            user_id=user_id, email=identity.email[:EMAIL_MAX],
        )  # fmt: skip
        self._db.add(row)
        try:
            self._db.commit()
        except IntegrityError as error:  # a concurrent link or sign-in took it
            self._db.rollback()
            raise _taken() from error

    def linked(self, user_id: int) -> list[LinkedIdentity]:
        rows = self._db.query(SsoIdentityRow).filter_by(user_id=user_id).order_by(SsoIdentityRow.id)
        return [LinkedIdentity(row.id, row.provider, row.email) for row in rows]

    def unlink(self, user_id: int, link_id: int) -> None:
        # Lock the user so two unlinks cannot each see the other link as the spare one.
        user = self._db.query(User).filter_by(id=user_id).with_for_update().one_or_none()
        row = self._db.query(SsoIdentityRow).filter_by(id=link_id, user_id=user_id).one_or_none()
        if user is None or row is None:
            raise NotFoundError("no such linked account")
        others = (
            self._db.query(SsoIdentityRow)
            .filter(SsoIdentityRow.user_id == user_id, SsoIdentityRow.id != link_id)
            .count()
        )
        if not others and not password_is_usable(user.password):
            raise ConflictError("this is your only way to sign in", "LAST_SIGN_IN_METHOD")
        self._db.delete(row)
        self._db.commit()
