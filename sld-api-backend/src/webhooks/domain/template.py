# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A message shape of the person's own: JSON whose texts hold `{{deployment.name}}` gaps.

Values go into parsed JSON, so nothing in an event can change the shape of the message.
"""

import json
import re
from typing import Any

_GAP = re.compile(r"\{\{\s*([A-Za-z0-9_.]+)\s*\}\}")


def parsed(template: str) -> dict:
    """The template as JSON, or ValueError."""
    shape = json.loads(template)
    if not isinstance(shape, dict):
        raise ValueError("the template must be a JSON object")
    return shape


def _look_up(event: dict, path: str) -> Any:
    value: Any = event
    for step in path.split("."):
        value = value.get(step) if isinstance(value, dict) else None
    return value


def _text(value: Any) -> str:
    if value is None:
        return ""
    return value if isinstance(value, str) else json.dumps(value)


def _fill(node: Any, event: dict) -> Any:
    if isinstance(node, dict):
        return {key: _fill(value, event) for key, value in node.items()}
    if isinstance(node, list):
        return [_fill(value, event) for value in node]
    if not isinstance(node, str):
        return node
    if whole := _GAP.fullmatch(node):  # a gap alone keeps the value's type
        return _look_up(event, whole[1])
    return _GAP.sub(lambda gap: _text(_look_up(event, gap[1])), node)


def rendered(template: str | None, event: dict) -> bytes:
    return json.dumps(_fill(parsed(template), event) if template else event).encode()
