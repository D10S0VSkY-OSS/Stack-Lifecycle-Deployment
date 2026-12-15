# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Who is calling, as the use cases see it: no ORM, no HTTP."""

import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class Principal:
    user_id: int
    username: str
    email: str
    via_api_key: bool = False
    # An API key belongs to one workspace; None for sessions and for legacy keys.
    api_key_workspace_id: uuid.UUID | None = None
    # A v2 key is capped to its role; None: the key acts with its user's rights.
    api_key_role_id: uuid.UUID | None = None
    # The UI language this user picked; None = not chosen.
    locale: str | None = None
    fullname: str = ""
