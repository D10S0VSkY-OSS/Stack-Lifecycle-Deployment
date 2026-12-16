# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The port every provider implements: one place an event can be sent to."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Message:
    body: bytes  # JSON
    event: str
    delivery: str  # the same in each retry, so a receiver can drop repeats
    timestamp: str
    signature: str | None = None  # only where the receiver holds a signing secret

    @property
    def labels(self) -> dict[str, str]:
        """What travels beside the body, as the provider's headers or attributes."""
        labels = {
            "X-SLD-Event": self.event,
            "X-SLD-Delivery": self.delivery,
            "X-SLD-Timestamp": self.timestamp,
        }
        return labels | ({"X-SLD-Signature": self.signature} if self.signature else {})


class NotDelivered(Exception):
    """The provider refused it; the text is safe to show (no address, no credential)."""


class Destination(Protocol):
    def target(self, config: dict) -> str:
        """Where it goes, in words a person may read: never a credential."""

    def check(self, config: dict) -> None:
        """Before it is stored. Raises UnsafeEndpoint."""

    def send(self, config: dict, message: Message) -> int | None:
        """The provider's HTTP status, or None when it took it and has none to give."""
