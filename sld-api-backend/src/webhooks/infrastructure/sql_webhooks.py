# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Webhooks, triggers and their history in one workspace."""

import secrets

from sqlalchemy.exc import IntegrityError

from src.shared_kernel.domain.errors import ConflictError
from src.tenancy.infrastructure.scoped import RowRepository
from src.webhooks.infrastructure.models import (
    Webhook,
    WebhookCall,
    WebhookDelivery,
    WebhookTrigger,
)


def new_secret() -> str:
    return "whsec_" + secrets.token_urlsafe(32)


class _Named(RowRepository):
    def add(self, row):
        self._add(row)
        try:
            self._db.commit()
        except IntegrityError:
            self._db.rollback()
            raise ConflictError("that name is taken", "WEBHOOK_NAME_TAKEN") from None
        self._db.refresh(row)
        return row


class SqlWebhooks(_Named):
    model = Webhook


class SqlTriggers(_Named):
    model = WebhookTrigger


class _History(RowRepository):
    parent: str

    def of(self, parent_id: int, request) -> list:
        query = self._query().filter(getattr(self.model, self.parent) == parent_id)
        return self.newest_first(request.cursor, request.limit, query)


class SqlDeliveries(_History):
    model, parent = WebhookDelivery, "webhook_id"


class SqlCalls(_History):
    model, parent = WebhookCall, "trigger_id"
