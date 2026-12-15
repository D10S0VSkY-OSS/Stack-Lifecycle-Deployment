# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A managed resource as read from the state, and what an adapter did to it."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

# (service, region or None) -> boto3 client built from the job's credentials
Clients = Callable[[str, str | None], Any]


@dataclass(frozen=True)
class Resource:
    address: str
    type: str
    id: str
    attributes: dict = field(default_factory=dict)

    @property
    def region(self) -> str | None:
        """arn:aws:<service>:<region>:...; None: the account's default region."""
        parts = str(self.attributes.get("arn") or self.id or "").split(":")
        is_arn = parts[0] == "arn" and len(parts) > 3
        return (parts[3] or None) if is_arn else None


@dataclass(frozen=True)
class Outcome:
    result: str  # stopped, started, scaled_to_zero, restored, already_off, already_on...
    saved: dict | None = None  # capacities read before scaling to zero


class PowerAdapter(Protocol):
    def off(self, clients: Clients, resource: Resource) -> Outcome: ...

    def on(self, clients: Clients, resource: Resource, saved: dict | None) -> Outcome: ...
