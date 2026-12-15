# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Use case: a person saves their own model connection."""

from __future__ import annotations

from collections.abc import Callable

from src.assistant.application.connection_dto import ConnectionIn
from src.assistant.domain.connection import (
    INVALID,
    ConnectionStore,
    ModelConnection,
    new_connection,
)
from src.assistant.domain.model import utc_now
from src.shared_kernel.domain.errors import ValidationFailedError


def save_connection(
    store: ConnectionStore,
    check_gateway: Callable[[str], None],
    user_id: int,
    data: ConnectionIn,
) -> ModelConnection:
    """Without a secret the saved one stays, but only for the same kind and URL: a key
    typed for one host is never sent to another."""
    saved = store.get(user_id) if data.secret is None else None
    secret = data.secret.get_secret_value() if data.secret else saved.secret if saved else ""
    fresh = new_connection(user_id, data.kind, secret, data.model, data.base_url, utc_now())
    if saved and (saved.kind, saved.base_url) != (fresh.kind, fresh.base_url):
        raise ValidationFailedError("a new kind or URL needs its own secret", INVALID)
    if fresh.base_url:
        check_gateway(fresh.base_url)
    store.save(fresh)
    return fresh
