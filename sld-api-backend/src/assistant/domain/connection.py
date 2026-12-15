# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A person's own connection to a model: which account answers their turns.

It belongs to one person and serves only that person's turns. The secret is kept out of
every representation; only the runtime that spawns the turn reads it."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Protocol
from urllib.parse import urlsplit

from src.shared_kernel.domain.errors import ValidationFailedError

MAX_SECRET = 16 * 1024
"""A Codex `auth.json` is a few KiB; keys and tokens are far shorter."""
INVALID = "CONNECTION_INVALID"
# No leading dash: the name ends up as a CLI argument.
MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@\[\]-]{0,127}")
SESSION_TOKENS = ("access_token", "refresh_token", "id_token")


class ConnectionKind(StrEnum):
    CLAUDE_SUBSCRIPTION = "claude_subscription"  # what `claude setup-token` prints
    ANTHROPIC_API = "anthropic_api"
    ANTHROPIC_GATEWAY = "anthropic_gateway"  # LiteLLM or any Anthropic-compatible URL
    CODEX_SUBSCRIPTION = "codex_subscription"  # the whole ~/.codex/auth.json
    OPENAI_API = "openai_api"


class ModelNotConnectedError(Exception):
    """The person asking has no connection of their own; nobody else's is ever used."""


@dataclass(frozen=True)
class ModelConnection:
    user_id: int
    kind: ConnectionKind
    secret: str = field(repr=False)
    model: str | None
    base_url: str | None
    updated_at: datetime

    def renewed(self, session: str, now: datetime) -> ModelConnection | None:
        """With the session file the Codex CLI rotated, or None unless it is newer:
        an older refresh token is already spent and must never replace a live one."""
        try:
            fresh = _session_file(session)
        except ValidationFailedError:
            return None
        if _last_refresh(fresh) <= _last_refresh(self.secret):
            return None
        return replace(self, secret=fresh, updated_at=now)


class ConnectionStore(Protocol):
    def get(self, user_id: int) -> ModelConnection | None: ...

    def save(self, connection: ModelConnection) -> None:
        """Creates or replaces the one connection of its person."""
        ...

    def swap(self, used: ModelConnection, fresh: ModelConnection) -> bool:
        """Saves `fresh` only while `used` is still the stored one; False otherwise."""
        ...

    def delete(self, user_id: int) -> None: ...


def new_connection(
    user_id: int,
    kind: ConnectionKind,
    secret: str,
    model: str | None,
    base_url: str | None,
    now: datetime,
) -> ModelConnection:
    """The checked connection; the errors name the field, never its value."""
    is_gateway = kind is ConnectionKind.ANTHROPIC_GATEWAY
    if is_gateway and not model:
        raise ValidationFailedError("a gateway needs a model name", INVALID)
    if model and not MODEL_NAME.fullmatch(model):
        raise ValidationFailedError("the model name is not valid", INVALID)
    if base_url and not is_gateway:
        raise ValidationFailedError("only a gateway takes a base URL", INVALID)
    return ModelConnection(
        user_id,
        kind,
        _session_file(secret) if kind is ConnectionKind.CODEX_SUBSCRIPTION else _key(secret),
        model or None,
        _base_url(base_url) if is_gateway else None,
        now,
    )


def _key(text: str) -> str:
    key = text.strip()
    if not key or len(key) > MAX_SECRET or not key.isascii() or not key.isprintable() or " " in key:
        raise ValidationFailedError("the key or token is empty or has spaces", INVALID)
    return key


def _base_url(text: str | None) -> str:
    url = (text or "").strip().rstrip("/")
    try:
        parts = urlsplit(url)
        valid = parts.scheme in ("http", "https") and bool(parts.hostname) and parts.port != 0
    except ValueError:
        valid = False
    if not valid or parts.username is not None or parts.query or parts.fragment:
        raise ValidationFailedError(
            "the base URL must be http(s)://host, with no credentials, query or fragment", INVALID
        )
    return url


def _session_file(text: str) -> str:
    """The `auth.json` of a ChatGPT sign-in, checked and compacted."""
    tokens = _parsed(text).get("tokens")
    if not isinstance(tokens, dict) or not all(
        isinstance(tokens.get(name), str) and tokens[name] for name in SESSION_TOKENS
    ):
        raise ValidationFailedError(
            "that is not the auth.json of a ChatGPT sign-in (run `codex login`)", INVALID
        )
    return json.dumps(_parsed(text), separators=(",", ":"))


def _parsed(text: str) -> dict[str, Any]:
    try:
        found = json.loads(text) if len(text) <= MAX_SECRET else None
    except ValueError:
        found = None
    return found if isinstance(found, dict) else {}


def _last_refresh(session: str) -> datetime:
    try:
        moment = datetime.fromisoformat(str(_parsed(session).get("last_refresh")))
    except ValueError:
        moment = datetime.min
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)
