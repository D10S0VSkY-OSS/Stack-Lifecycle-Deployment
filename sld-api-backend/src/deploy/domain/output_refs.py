# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Output references inside deploy variables.

Two forms: ``${deployments.<id>.outputs.<name>}`` reads another deployment's output,
``${<step>.outputs.<name>}`` an upstream workflow step's. A value that is exactly one
reference takes the output as it is (list, map, number); inside longer text it is
written as text. A reference that cannot be resolved stops the launch.
"""

import json
import re
from collections.abc import Callable
from typing import Any

DEPLOYMENT_REF = re.compile(r"\$\{deployments\.(\d+)\.outputs\.([A-Za-z0-9_-]+)\}")
STEP_REF = re.compile(r"\$\{([A-Za-z0-9_-]+)\.outputs\.([A-Za-z0-9_-]+)\}")

Lookup = Callable[[str, str], Any]  # (source, output name) -> value


class UnresolvedReferenceError(ValueError):
    """A reference names a source or an output that is not there or not allowed."""


def sources(value: Any, pattern: re.Pattern) -> set[str]:
    """Every source (deployment id or step key) the value references."""
    if isinstance(value, str):
        return {m.group(1) for m in pattern.finditer(value)}
    items = value.values() if isinstance(value, dict) else value if isinstance(value, list) else ()
    return set().union(*(sources(v, pattern) for v in items))


def _text(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value)


def substitute(value: Any, pattern: re.Pattern, lookup: Lookup) -> Any:
    """The value with every reference replaced; lookup raises when one cannot resolve."""
    if isinstance(value, str):
        whole = pattern.fullmatch(value)
        if whole:
            return lookup(whole.group(1), whole.group(2))
        return pattern.sub(lambda m: _text(lookup(m.group(1), m.group(2))), value)
    if isinstance(value, list):
        return [substitute(v, pattern, lookup) for v in value]
    if isinstance(value, dict):
        return {k: substitute(v, pattern, lookup) for k, v in value.items()}
    return value


def from_outputs(outputs: dict[str, dict[str, Any]], source: str) -> Lookup:
    """Lookup over one source's terraform-shaped outputs; sensitive ones never leave."""

    def lookup(_source: str, name: str) -> Any:
        meta = outputs.get(name)
        if not isinstance(meta, dict) or "value" not in meta:
            raise UnresolvedReferenceError(f"{source} has no output {name!r}")
        if meta.get("sensitive"):
            raise UnresolvedReferenceError(f"output {name!r} of {source} is sensitive")
        return meta["value"]

    return lookup
