# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Where to land after sign-in: only a path on this host, read the strictest way, so a
browser can never parse it as another origin (open redirect)."""

import re
from urllib.parse import urlsplit

HOME = "/"
_PRINTABLE_ASCII = re.compile(r"^[\x21-\x7e]+$")  # no spaces, tabs, CR, LF or non-ASCII
# Encoded separators and control characters: a later decode could turn them into "//".
_ENCODED_TRAPS = re.compile(r"%(2f|5c|[01][0-9a-f]|7f)", re.IGNORECASE)


def safe_return_path(value: str | None) -> str:
    if not value or not _PRINTABLE_ASCII.match(value) or "\\" in value:
        return HOME
    if not value.startswith("/") or value.startswith("//") or _ENCODED_TRAPS.search(value):
        return HOME
    parts = urlsplit(value)
    if parts.scheme or parts.netloc or parts.path.startswith("//"):
        return HOME
    return value
