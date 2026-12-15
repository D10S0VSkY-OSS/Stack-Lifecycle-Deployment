# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Which user an SSO identity signs in as.

1. A known (provider, subject) is its user.
2. Else exactly one account with that email (any case) is linked; two or more refuse.
   Linking replaces the account's password with a random one: a password set before
   the owner proved the email (by an admin, or by whoever typed that address) must not
   keep a way into the account the owner is about to use.
3. Else a new pending account with no workspace: the owner creates one in
   onboarding, or accepts an invitation.
"""

import datetime
import secrets

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.identity.domain.sso import SsoIdentity, SsoRefusedError, canonical_username
from src.identity.infrastructure.sso_models import SsoIdentityRow
from src.users.infrastructure.models import User

PENDING_ROLE = "pending"
# Not a bcrypt hash: no password ever matches it, and it says so (unlink reads it).
# Older SSO rows hold a bcrypt hash of a random token and read as usable.
UNUSABLE_PREFIX = "!"


def _unusable_password() -> str:
    return UNUSABLE_PREFIX + secrets.token_urlsafe(32)


def password_is_usable(stored: str | None) -> bool:
    return bool(stored) and not stored.startswith(UNUSABLE_PREFIX)


class SqlSsoAccounts:
    def __init__(self, db: Session, signup: bool = True) -> None:
        self._db, self._signup = db, signup

    def sign_in(self, identity: SsoIdentity) -> int:
        linked = (
            self._db.query(SsoIdentityRow)
            .filter_by(provider=identity.provider, subject=identity.subject)
            .one_or_none()
        )
        if not (linked or identity.email_verified):  # never match an unverified email
            raise SsoRefusedError("unverified email and no linked account")
        user = self._db.get(User, linked.user_id) if linked else self._link(identity)
        if user is None or not user.is_active:
            raise SsoRefusedError("account is inactive")
        return user.id

    def _link(self, identity: SsoIdentity) -> User:
        matches = self._db.query(User).filter(func.lower(User.email) == identity.email).limit(2)
        found = list(matches)
        if len(found) > 1:
            raise SsoRefusedError("several accounts share this email")
        if found and not found[0].is_active:
            raise SsoRefusedError("account is inactive")
        if not (found or self._signup):
            raise SsoRefusedError("no account with this email and sign-up is off")
        user = found[0] if found else self._new_user(identity)
        user.password = _unusable_password()
        row = SsoIdentityRow(
            provider=identity.provider, subject=identity.subject,
            user_id=user.id, email=identity.email,
        )  # fmt: skip
        self._db.add(row)
        try:
            self._db.commit()
        except IntegrityError as error:  # a concurrent first sign-in won: try again
            self._db.rollback()
            raise SsoRefusedError("concurrent first sign-in") from error
        return user

    def _new_user(self, identity: SsoIdentity) -> User:
        name = (identity.display_name or identity.email.split("@")[0])[:60]
        taken = self._db.query(User.id).filter(User.fullname == name).first()
        user = User(
            username=canonical_username(identity.email),
            fullname=f"{name} ({identity.email})"[:100] if taken else name,
            email=identity.email,
            password=_unusable_password(),
            role=[PENDING_ROLE],
            squad=[],
            is_active=True,
            created_at=datetime.datetime.now(),
        )
        self._db.add(user)
        self._db.flush()
        return user
