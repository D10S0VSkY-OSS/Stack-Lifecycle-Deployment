# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Integrations of one workspace (v2); secrets are sealed with the vault key."""

from src.integrations.infrastructure.models import Integration
from src.shared.security.vault import decrypt, encrypt
from src.tenancy.infrastructure.scoped import RowRepository


class SqlIntegrations(RowRepository):
    model = Integration

    def named(self, name: str) -> Integration | None:
        return self._query().filter(Integration.name == name).first()

    def of_provider(self, provider: str) -> list[Integration]:
        return self._query().filter(Integration.provider == provider).all()


def seal(value: str) -> str:
    return encrypt(value)


def opened(row: Integration) -> dict:
    """The secrets of row, for the connection check only."""
    return {"token": decrypt(row.token), "base_url": row.base_url, "username": row.username}
