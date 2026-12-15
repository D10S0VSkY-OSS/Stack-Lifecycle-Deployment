# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What a variables.tf declaration is, and which widgets can edit it.

The worker hands variables over already parsed, but its HCL2 path strips every
`${` and `}`: `object({ a = string })` arrives as `object({"a": "string")` and
quotes inside `contains([...])` are gone. Parsing here is tolerant of that.
"""

from __future__ import annotations

import re
from typing import Any

STRING, NUMBER, BOOL = "string", "number", "bool"
LIST, MAP, OBJECT, OBJECT_LIST, ANY = "list", "map", "object", "object_list", "any"

# The first widget of each kind is its default.
WIDGETS: dict[str, tuple[str, ...]] = {
    STRING: ("text", "select", "password", "textarea"),
    NUMBER: ("number", "select"),
    BOOL: ("toggle",),
    LIST: ("tags", "multiselect", "json"),
    MAP: ("keyvalue", "json"),
    OBJECT: ("group", "json"),
    OBJECT_LIST: ("rows", "json"),
    ANY: ("json",),
}

_TYPE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^string$"), STRING),
    (re.compile(r"^number$"), NUMBER),
    (re.compile(r"^bool$"), BOOL),
    (re.compile(r"^(list|set|tuple)\((string|number|bool)\)$"), LIST),
    (re.compile(r"^map\((string|number|bool|any)\)$"), MAP),
    (re.compile(r"^object\(\{.*$"), OBJECT),
    (re.compile(r"^(list|set)\(object\(\{.*$"), OBJECT_LIST),
)

_DEFAULT_KINDS: tuple[tuple[type, str], ...] = (
    (bool, BOOL),  # before int: bool is an int in Python
    (int, NUMBER),
    (float, NUMBER),
    (str, STRING),
    (list, LIST),
    (dict, MAP),
)

_SUBFIELD = re.compile(r'"?(\w+)"?\s*[:=]\s*"?(string|number|bool)"?')
_CONTAINS = re.compile(r"contains\(\s*\[([^\]]*)\]")
# Quoted (python-hcl2) or, from older parses, unquoted up to `, var.`.
_REGEX = re.compile(r'regex\(\s*(?:"((?:[^"\\]|\\.)*)"|(.*?)\s*,\s*var\.)')


def kind_of(declared_type: Any, default: Any) -> str:
    """Kind of a variable from its `type`, or from its default when untyped."""
    if isinstance(declared_type, str) and declared_type.strip():
        text = re.sub(r'[\s"]', "", declared_type)  # HCL1 keeps quotes: map("string")
        return next((kind for rx, kind in _TYPE_PATTERNS if rx.match(text)), ANY)
    if default is None:
        return STRING
    return next((kind for py, kind in _DEFAULT_KINDS if isinstance(default, py)), ANY)


def subfields(declared_type: Any) -> list[dict[str, str]]:
    """Primitive attributes of an `object({...})` type, in declaration order."""
    if not isinstance(declared_type, str):
        return []
    return [{"name": n, "kind": k} for n, k in _SUBFIELD.findall(declared_type)]


def _conditions(validation: Any) -> list[str]:
    blocks = validation if isinstance(validation, list) else [validation]
    return [str(b.get("condition", "")) for b in blocks if isinstance(b, dict)]


def allowed_values(validation: Any) -> list[str]:
    """Values of a `contains([...], var.x)` validation, quotes or not."""
    for condition in _conditions(validation):
        found = _CONTAINS.search(condition)
        if found:
            items = (i.strip().strip("\"'") for i in found.group(1).split(","))
            return [i for i in items if i]
    return []


def pattern_of(validation: Any) -> str | None:
    """A `regex(...)` validation as a pattern, when it survived parsing intact.

    Older worker parses dropped every `}`, so a pattern with unbalanced braces
    is a mangled one and is never enforced (resync the stack to fix it).
    """
    for condition in _conditions(validation):
        found = _REGEX.search(condition)
        pattern = found and (found.group(1) or found.group(2))
        if pattern and pattern.count("{") == pattern.count("}") and _compiles(pattern):
            return pattern
    return None


def _compiles(pattern: str) -> bool:
    try:
        re.compile(pattern)
    except re.error:
        return False
    return True
