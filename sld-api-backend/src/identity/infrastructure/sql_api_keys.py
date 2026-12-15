# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workspace API keys: the same api_keys rows v1 uses, always inside one workspace."""

import secrets

from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.pagination import PageRequest
from src.tenancy.infrastructure.scoped import ScopedRepository
from src.users.infrastructure.models import ApiKey
from src.users.infrastructure.repositories import hash_api_key

KEY_PREFIX = "sld_"  # what the guard recognises as an API key


def new_secret() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(32)


class SqlApiKeys(ScopedRepository):
    model = ApiKey

    def page(self, request: PageRequest) -> list[ApiKey]:
        query = self._query()
        if request.cursor and request.cursor.isdigit():
            query = query.filter(ApiKey.id > int(request.cursor))
        return query.order_by(ApiKey.id).limit(request.limit + 1).all()

    def find(self, ref: str) -> ApiKey | None:
        if not ref.isdigit():
            return None
        return self._query().filter(ApiKey.id == int(ref)).first()

    def mint(self, user_id: int, name: str, role_id) -> tuple[ApiKey, str]:
        secret = new_secret()
        row = ApiKey(
            user_id=user_id,
            name=name,
            prefix=secret[:12],
            key_hash=hash_api_key(secret),
            role_id=role_id,
            revoked=False,
            created_at=utc_now(),
        )
        self._add(row)
        self._db.commit()
        return row, secret

    def rotate(self, row: ApiKey) -> str:
        """Same key, new secret: the old one stops working at once."""
        secret = new_secret()
        row.prefix, row.key_hash = secret[:12], hash_api_key(secret)
        self._db.commit()
        return secret

    def revoke(self, row: ApiKey) -> None:
        row.revoked = True
        self._db.commit()
