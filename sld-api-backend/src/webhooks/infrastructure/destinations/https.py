# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A POST to one public host: pinned address, no redirects, the answer is not read."""

from src.integrations.infrastructure.safe_http import PinnedSession

TIMEOUT = 4


def post(url: str, body: bytes, headers: dict) -> int:
    with PinnedSession(url) as session:
        with session.post(url, data=body, headers=headers, timeout=TIMEOUT, stream=True) as answer:
            return answer.status_code
