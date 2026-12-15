# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Server-side check of deploy variables against a stack form.

Lenient where Terraform is (it turns "2" into a number and 2 into a string),
strict on what the form promises: types, allowed values, patterns, required.
Unknown keys pass: a tfvars file or an engine may use them.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from src.stack_forms.domain.variable_kinds import (
    ANY,
    BOOL,
    LIST,
    MAP,
    NUMBER,
    OBJECT,
    OBJECT_LIST,
    STRING,
)

_NUMERIC = re.compile(r"^-?\d+(\.\d+)?$")


def _is_number(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    return isinstance(value, int | float) or bool(_NUMERIC.match(str(value)))


TYPE_CHECKS: dict[str, Callable[[Any], bool]] = {
    STRING: lambda v: isinstance(v, str | int | float | bool),
    NUMBER: _is_number,
    BOOL: lambda v: isinstance(v, bool) or v in ("true", "false"),
    LIST: lambda v: isinstance(v, list),
    MAP: lambda v: isinstance(v, dict),
    OBJECT: lambda v: isinstance(v, dict),
    OBJECT_LIST: lambda v: isinstance(v, list) and all(isinstance(i, dict) for i in v),
    ANY: lambda v: True,
}


def blank(value: Any) -> bool:
    return value is None or value == ""


def visible(field: dict[str, Any], values: dict[str, Any]) -> bool:
    rule = field.get("visible_when")
    if not rule:
        return True
    return values.get(rule.get("field")) == rule.get("equals")


def _items(value: Any) -> list[Any]:
    return value if isinstance(value, list) else [value]


def _field_errors(name: str, field: dict[str, Any], value: Any) -> list[str]:
    if not TYPE_CHECKS[field["kind"]](value):
        return [f"{name}: expected {field['kind']}"]
    options = [str(o) for o in field.get("options") or []]
    if options and any(str(v) not in options for v in _items(value)):
        return [f"{name}: not one of {', '.join(options)}"]
    pattern = field.get("pattern")
    if pattern and isinstance(value, str) and not re.fullmatch(pattern, value):
        return [f"{name}: does not match {pattern}"]
    return []


def _missing(field: dict[str, Any], values: dict[str, Any], has_tfvars: bool) -> bool:
    needed = field.get("required") and field.get("default") is None
    return bool(needed) and not has_tfvars and visible(field, values)


def check_values(
    form: dict[str, Any],
    values: dict[str, Any],
    has_tfvars: bool,
    kept: frozenset[str] = frozenset(),
) -> list[str]:
    """Every problem of `values` under `form`; an empty list means valid.

    `kept` are stored secrets restored from a placeholder: never checked, so a
    rule cannot be used to probe them. Messages never include a value.
    """
    errors: list[str] = []
    live = {n: f for n, f in form.get("fields", {}).items() if f.get("status") != "removed"}
    secret = kept | {n for n, f in live.items() if f.get("sensitive")}
    public = {n: v for n, v in values.items() if n not in secret}  # conditions never see secrets
    for name, field in live.items():
        value = values.get(name)
        if blank(value):
            errors += [f"{name}: required"] if _missing(field, public, has_tfvars) else []
            continue
        errors += [] if name in kept else _field_errors(name, field, value)
    return errors
