# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Logo rules: PNG, JPEG or WebP decided by the file's own bytes, never its name.

No SVG (a script inside an image served from our origin is stored XSS), no GIF, and no
bytes after the image's end marker: that is where a PNG+HTML polyglot hides its page.
"""

from collections.abc import Callable
from dataclasses import dataclass

from src.shared_kernel.domain.errors import ValidationFailedError

MAX_BYTES = 2 * 1024 * 1024
# The whole upload request: the logo plus room for the multipart framing.
MAX_UPLOAD_BYTES = MAX_BYTES + 200 * 1024
MAX_SIDE = 512
PNG = "image/png"
JPEG = "image/jpeg"
WEBP = "image/webp"

_MAGIC: dict[str, Callable[[bytes], bool]] = {
    PNG: lambda b: b.startswith(b"\x89PNG\r\n\x1a\n"),
    JPEG: lambda b: b.startswith(b"\xff\xd8\xff"),
    WEBP: lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP",
}

# The file must stop where the image does.
_ENDS_CLEAN: dict[str, Callable[[bytes], bool]] = {
    PNG: lambda b: b.endswith(b"IEND\xaeB`\x82"),
    JPEG: lambda b: b.endswith(b"\xff\xd9"),
    WEBP: lambda b: int.from_bytes(b[4:8], "little") + 8 == len(b),
}


@dataclass(frozen=True)
class LogoImage:
    data: bytes
    mime: str
    sha: str


def refused(message: str, code: str) -> ValidationFailedError:
    return ValidationFailedError(message, code)


def sniff(data: bytes) -> str:
    """The image type of data, or LOGO_TYPE when it is none of the three or is padded."""
    if len(data) > MAX_BYTES:
        raise refused("the logo is larger than 2 MB", "LOGO_TOO_LARGE")
    kind = next((mime for mime, matches in _MAGIC.items() if matches(data)), None)
    if kind is None:
        raise refused("the logo must be a PNG, JPEG or WebP image", "LOGO_TYPE")
    if not _ENDS_CLEAN[kind](data):
        raise refused("the logo carries data after the image", "LOGO_TYPE")
    return kind
