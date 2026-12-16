# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What a webhook can subscribe to, and when a failed delivery is tried again."""

from datetime import timedelta
from typing import Literal

Topic = Literal[
    "deployment.started",
    "deployment.succeeded",
    "deployment.failed",
    "drift.detected",
    "workflow.finished",
]
PING = "webhook.test"

RETRY_AFTER = (
    timedelta(minutes=1),
    timedelta(minutes=5),
    timedelta(minutes=30),
    timedelta(hours=2),
    timedelta(hours=8),
)


def retry_after(attempts: int) -> timedelta | None:
    """The wait after that many failed attempts; None = give up."""
    return RETRY_AFTER[attempts - 1] if attempts <= len(RETRY_AFTER) else None
