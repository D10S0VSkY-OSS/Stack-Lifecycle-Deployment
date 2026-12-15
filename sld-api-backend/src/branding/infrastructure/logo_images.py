# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Decode a sniffed logo and draw it again with Pillow: only the pixels survive.

Metadata (EXIF, ICC, text chunks) and anything else the file carried are left behind;
the result is scaled down to MAX_SIDE and saved in the type the bytes declared.
"""

from io import BytesIO

from PIL import Image, UnidentifiedImageError

from src.branding.domain.logo import JPEG, MAX_SIDE, PNG, WEBP, refused

# Refused before decoding: a small file can declare a huge canvas (decompression bomb).
MAX_PIXELS = 25_000_000

# mime -> (Pillow format, save options)
_FORMATS: dict[str, tuple[str, dict]] = {
    PNG: ("PNG", {"optimize": True}),
    JPEG: ("JPEG", {"quality": 90}),
    WEBP: ("WEBP", {"quality": 90}),
}


def _unreadable() -> Exception:
    return refused("the logo could not be read as an image", "LOGO_UNREADABLE")


def _has_alpha(image: Image.Image) -> bool:
    return image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info


def _pixels_only(image: Image.Image, fmt: str) -> Image.Image:
    mode = "RGBA" if _has_alpha(image) and fmt != "JPEG" else "RGB"
    clean = image.convert(mode)
    clean.info = {}  # convert() copies the source's metadata
    clean.thumbnail((MAX_SIDE, MAX_SIDE))
    return clean


def _decode(data: bytes, fmt: str) -> Image.Image:
    try:
        with Image.open(BytesIO(data), formats=[fmt]) as image:
            if image.width * image.height > MAX_PIXELS:
                raise _unreadable()
            image.load()
            return _pixels_only(image, fmt)
    except UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError:
        raise _unreadable() from None


def reencode(data: bytes, mime: str) -> bytes:
    """The logo redrawn from its pixels, in the same type; LOGO_UNREADABLE if it won't decode."""
    fmt, options = _FORMATS[mime]
    out = BytesIO()
    _decode(data, fmt).save(out, fmt, **options)
    return out.getvalue()
