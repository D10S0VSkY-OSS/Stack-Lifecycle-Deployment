# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The UI's languages and which one a person sees.

Mine, else the workspace's default, else the browser's (Accept-Language, or the
language picked on the sign-in page, which the web sends in its place), else Spanish.
"""

from typing import Literal

Locale = Literal["es", "en", "fr", "de", "pt"]
LOCALES: tuple[str, ...] = ("es", "en", "fr", "de", "pt")
DEFAULT_LOCALE = "es"

# What the assistant is told to answer in.
LANGUAGE_NAMES = {
    "es": "Spanish (Spain)",
    "en": "English",
    "fr": "French",
    "de": "German",
    "pt": "Portuguese (Portugal)",
}


def _weighted(part: str) -> tuple[float, str]:
    tag, _, params = part.strip().partition(";")
    quality = params.strip().removeprefix("q=")
    try:
        weight = float(quality) if params else 1.0
    except ValueError:
        weight = 0.0
    return weight, tag.strip().split("-")[0].lower()


def browser_locale(accept_language: str | None) -> str | None:
    """The best supported language of an Accept-Language header; None if none is."""
    parts = (accept_language or "")[:256].split(",")
    # sorted is stable: equal weights keep the header's order.
    ranked = sorted((_weighted(p) for p in parts), key=lambda found: -found[0])
    return next((tag for weight, tag in ranked if weight > 0 and tag in LOCALES), None)


def effective_locale(mine: str | None, workspace: str | None, browser: str | None) -> str:
    """The first known one of mine, the workspace's and the browser's; else Spanish."""
    return next((v for v in (mine, workspace, browser) if v in LOCALES), DEFAULT_LOCALE)
