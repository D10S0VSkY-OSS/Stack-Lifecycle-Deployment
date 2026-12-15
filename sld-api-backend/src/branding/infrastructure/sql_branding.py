# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Branding storage of one workspace: every read and write is keyed by its id."""

import uuid
from dataclasses import asdict

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, undefer

from src.branding.domain.logo import LogoImage
from src.branding.domain.look import Look
from src.branding.infrastructure.models import WorkspaceBrandingRow
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import ConflictError


class SqlBranding:
    def __init__(self, db: Session, workspace_id: uuid.UUID) -> None:
        self._db = db
        self._workspace_id = workspace_id

    def find(self) -> WorkspaceBrandingRow | None:
        return self._db.get(WorkspaceBrandingRow, self._workspace_id)

    def logo(self) -> LogoImage | None:
        row = (
            self._db.query(WorkspaceBrandingRow)
            .options(undefer(WorkspaceBrandingRow.logo))
            .filter(WorkspaceBrandingRow.workspace_id == self._workspace_id)
            .first()
        )
        if row is None or row.logo is None:
            return None
        return LogoImage(row.logo, row.logo_type, row.logo_sha)

    def save_look(self, look: Look, user_id: int) -> WorkspaceBrandingRow:
        return self._write(user_id, **asdict(look))

    def save_logo(self, image: LogoImage | None, user_id: int) -> WorkspaceBrandingRow:
        fields = asdict(image) if image else {"data": None, "mime": None, "sha": None}
        return self._write(
            user_id, logo=fields["data"], logo_type=fields["mime"], logo_sha=fields["sha"]
        )

    def _write(self, user_id: int, **fields) -> WorkspaceBrandingRow:
        row = self.find() or WorkspaceBrandingRow(workspace_id=self._workspace_id)
        for name, value in fields.items():
            setattr(row, name, value)
        row.updated_by, row.updated_at = user_id, utc_now()
        self._db.add(row)
        try:
            self._db.commit()
        except IntegrityError as err:  # two first saves at once: one wins, the other retries
            self._db.rollback()
            raise ConflictError(
                "branding changed meanwhile, try again", "BRANDING_CONFLICT"
            ) from err
        return row
