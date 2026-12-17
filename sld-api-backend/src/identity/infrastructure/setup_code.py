# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Who may create the first administrator of an install others can reach.

On a loopback address, whoever opens the page. Anywhere else, whoever can run `python -m
src.identity.infrastructure.setup_code` in the API container: the code is derived from the
install's own secret, so every replica agrees on it and there is nothing to configure or store."""

import hashlib
import hmac
from urllib.parse import urlsplit

from config.api import settings

_LOCAL = {"localhost", "127.0.0.1", "::1"}


def setup_code() -> str | None:
    """None: this install is only reachable from its own machine."""
    if urlsplit(settings.PUBLIC_URL).hostname in _LOCAL:
        return None
    digest = hmac.new(settings.SECRET_KEY.encode(), b"first-administrator", hashlib.sha256)
    return digest.hexdigest()[:20]


def accepts(code: str | None) -> bool:
    expected = setup_code()
    return expected is None or hmac.compare_digest((code or "").encode(), expected.encode())


if __name__ == "__main__":
    print(setup_code() or "This install needs no code.")
