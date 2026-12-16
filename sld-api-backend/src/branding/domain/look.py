# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""How a workspace looks: presets, fonts and the WCAG AA rule.

The contrast rule mirrors web/features/appearance/lib/branding-css.ts and
web/packages/ui/src/contrast.ts, so the browser and the API refuse the same colours.
"""

from dataclasses import dataclass

from src.shared_kernel.domain.errors import ValidationFailedError

DEFAULT_PRESET = "minimal"
PLATFORM_NAME_MAX = 40
AA_TEXT = 4.5
LIGHT_INK = "#FFFFFF"
DARK_INK = "#111827"


@dataclass(frozen=True)
class Surfaces:
    background: str
    foreground: str
    card: str


# Light-mode surfaces of each preset (web/packages/ui/src/theme-presets.ts).
PRESET_SURFACES: dict[str, Surfaces] = {
    "volt": Surfaces("#F5F8FB", "#262B40", "#FFFFFF"),
    "kiboup": Surfaces("#F8F9FA", "#111111", "#FFFFFF"),
    "minimal": Surfaces("#FFFFFF", "#000000", "#FFFFFF"),
    "corporate": Surfaces("#F5F2EA", "#1F2A24", "#FFFDF8"),
    "embudo": Surfaces("#F6F7F9", "#14161B", "#FFFFFF"),
}
# Faces the web app self-hosts; None keeps the preset's own.
FONTS = frozenset({"inter", "montserrat", "serif", "mono"})


@dataclass(frozen=True)
class Look:
    """Everything but the logo. Colours are `#RRGGBB` upper case or None (the preset's)."""

    preset: str = DEFAULT_PRESET
    platform_name: str | None = None
    primary: str | None = None
    accent: str | None = None
    background: str | None = None
    text: str | None = None
    font: str | None = None
    sidebar_top: str | None = None
    sidebar_bottom: str | None = None


def _channel(value: int) -> float:
    s = value / 255
    return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4


def luminance(hex_colour: str) -> float:
    n = int(hex_colour[1:], 16)
    r, g, b = (_channel((n >> shift) & 255) for shift in (16, 8, 0))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: str, b: str) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def readable_ink(backgrounds: list[str]) -> str | None:
    """White or near-black, whichever reads on every stop at AA; None when neither does."""
    worst = {
        ink: min(contrast_ratio(ink, bg) for bg in backgrounds) for ink in (LIGHT_INK, DARK_INK)
    }
    best = max(worst, key=worst.get)
    return best if worst[best] >= AA_TEXT else None


def _text_reads(look: Look) -> bool:
    if not (look.text or look.background):
        return True
    surfaces = PRESET_SURFACES[look.preset]
    text = look.text or surfaces.foreground
    background = look.background or surfaces.background
    worst = min(contrast_ratio(text, background), contrast_ratio(text, surfaces.card))
    return worst >= AA_TEXT


def _sidebar_reads(look: Look) -> bool:
    if not (look.sidebar_top and look.sidebar_bottom):
        return True
    return readable_ink([look.sidebar_top, look.sidebar_bottom]) is not None


def ensure_readable(look: Look) -> Look:
    """Refuse text the members could not read (WCAG AA, 4.5:1)."""
    if not _text_reads(look):
        raise ValidationFailedError(
            "text and background contrast is below WCAG AA (4.5:1)", "LOW_CONTRAST"
        )
    if not _sidebar_reads(look):
        raise ValidationFailedError(
            "no text colour reads on that sidebar gradient at WCAG AA", "LOW_SIDEBAR_CONTRAST"
        )
    return look
