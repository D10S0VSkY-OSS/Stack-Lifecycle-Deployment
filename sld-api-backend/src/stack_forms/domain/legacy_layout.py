# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Sections from the legacy description metadata the old dashboard used.

Two shapes: `"A1|Network|The VPC CIDR"` (order|group|help, an empty group
inherits the letter's) or lines `order: A1`, `vars_group: Network`,
`description: ...`. The letter of `order` is the section, the number the place.
"""

from __future__ import annotations

import re
from typing import Any, NamedTuple

_ORDER = re.compile(r"^([A-Za-z])(\d*)$")
_KEY_VALUES = re.compile(r"(\w+): ([^\n]*)")


class Placement(NamedTuple):
    letter: str
    position: int
    group: str
    help: str


def _pipe(description: str) -> tuple[str, str, str] | None:
    if description.count("|") < 2:
        return None
    order, group, help_text = (p.strip() for p in description.split("|", 2))
    return order, group, help_text


def _lines(description: str) -> tuple[str, str, str] | None:
    found = dict(_KEY_VALUES.findall(description))
    if "order" not in found or "vars_group" not in found:
        return None
    clean = (found.get("description") or "").strip().strip("\"'")
    return found["order"].strip(), found["vars_group"].strip().strip('"'), clean


def placement(description: Any) -> Placement | None:
    text = str(description or "")
    parsed = _lines(text) or _pipe(text)
    order = _ORDER.match(parsed[0]) if parsed else None
    if not parsed or not order:
        return None
    return Placement(order.group(1).upper(), int(order.group(2) or 0), parsed[1], parsed[2])


def legacy_sections(placements: dict[str, Placement]) -> list[dict[str, Any]]:
    """One section per order letter, fields by their number, titled by group."""
    ordered = sorted(placements.items(), key=lambda item: (item[1].letter, item[1].position))
    sections: dict[str, dict[str, Any]] = {}
    for name, where in ordered:
        section = sections.setdefault(
            where.letter, {"id": f"group-{where.letter.lower()}", "title": "", "fields": []}
        )
        section["title"] = section["title"] or where.group
        section["fields"].append(name)
    return [{**s, "title": s["title"] or s["id"]} for s in sections.values()]
