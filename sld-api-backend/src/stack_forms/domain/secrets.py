# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Sensitive variables never travel back to a browser.

Responses carry PLACEHOLDER instead of the value; a write that sends the
placeholder back means "keep what is stored" (or, with nothing stored, "use
the stack default"), so a secret is never round-tripped through a client.
"""

from __future__ import annotations

from typing import Any

PLACEHOLDER = "__sld_sensitive_unchanged__"


def sensitive_names(var_json: dict[str, Any] | None) -> frozenset[str]:
    variables = (var_json or {}).get("variable") or {}
    return frozenset(
        name for name, v in variables.items() if isinstance(v, dict) and v.get("sensitive")
    )


def mask(values: dict[str, Any] | None, names: frozenset[str]) -> dict[str, Any]:
    """A copy with every set sensitive value replaced by the placeholder."""
    out = dict(values or {})
    for name in names & out.keys():
        if out[name] not in (None, ""):
            out[name] = PLACEHOLDER
    return out


def mask_defaults(variables: dict[str, Any], names: frozenset[str]) -> dict[str, Any]:
    """Variable declarations with the default of sensitive ones masked."""
    out = {}
    for name, v in variables.items():
        masked = name in names and isinstance(v, dict) and "default" in v
        copied = dict(v) if isinstance(v, dict) else v  # callers annotate these in place
        out[name] = {**v, "default": PLACEHOLDER} if masked else copied
    return out


def restore(values: dict[str, Any] | None, stored: dict[str, Any] | None) -> dict[str, Any]:
    """Placeholders become the stored value; without one the key is dropped."""
    kept = stored or {}
    out = {}
    for name, value in (values or {}).items():
        if value != PLACEHOLDER:
            out[name] = value
        elif name in kept and kept[name] != PLACEHOLDER:
            out[name] = kept[name]
    return out
