# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Cloud cost recommendations of a workspace's own accounts.

Each provider has one advisor: given the account's own credentials it answers
that cloud's read-only recommendations. Nothing here ever uses the platform's
credentials: an account the workspace cannot open on its own is reported, not
read with someone else's keys.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

Advisor = Callable[[object], dict]
"""An account's opened credentials → that cloud's recommendations (read only)."""


@dataclass(frozen=True)
class AccountAdvice:
    account_id: str
    account_name: str
    provider: str
    advice: dict = field(default_factory=dict)
    error: str | None = None


class AccountNotUsable(Exception):
    """The account cannot be opened with its own credentials (e.g. pod role)."""
