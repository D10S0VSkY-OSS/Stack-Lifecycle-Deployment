# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""user_avatars: the SSO profile photo of a user, read by the user or a co-member."""

import uuid

from sqlalchemy.orm import Session

from src.identity.domain.sso import ProfilePhoto
from src.identity.infrastructure.sso_models import UserAvatarRow
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.infrastructure.models import WorkspaceMemberRow
from src.users.infrastructure.models import User


def _photo(row: UserAvatarRow | None) -> ProfilePhoto | None:
    return ProfilePhoto(row.content_type, row.data) if row else None


class SqlUserAvatars:
    def __init__(self, db: Session) -> None:
        self._db = db

    def save(self, user_id: int, photo: ProfilePhoto) -> None:
        try:
            self._db.merge(
                UserAvatarRow(
                    user_id=user_id, content_type=photo.mime, data=photo.data,
                    updated_at=utc_now(),
                )
            )  # fmt: skip
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise

    def of_user(self, user_id: int) -> ProfilePhoto | None:
        return _photo(self._db.get(UserAvatarRow, user_id))

    def of_member(self, workspace_id: uuid.UUID, username: str) -> ProfilePhoto | None:
        """None too when username is no member of the workspace: both look the same."""
        row = (
            self._db.query(UserAvatarRow)
            .join(User, User.id == UserAvatarRow.user_id)
            .join(WorkspaceMemberRow, WorkspaceMemberRow.user_id == User.id)
            .filter(User.username == username, WorkspaceMemberRow.workspace_id == workspace_id)
            .one_or_none()
        )
        return _photo(row)
