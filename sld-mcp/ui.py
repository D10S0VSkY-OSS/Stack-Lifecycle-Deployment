# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""UI payloads the SLD assistant draws in the chat: checked here, rendered by the web.

A2UI surfaces are built from a flat component list and a data model; anything outside
the SLD catalog is refused. Charts carry real rows computed by the API, so no number
in them comes from the model."""

from __future__ import annotations

import html
import json
import re
import unicodedata
import uuid
from collections.abc import Iterator
from typing import Any, NoReturn

PROTOCOL = "1.0"
CATALOG_ID = "sld/assistant/v1"
COMPONENTS = frozenset(
    {
        *("Text", "Icon", "Row", "Column", "List", "Card", "Tabs", "Modal", "Divider"),
        *("Button", "TextField", "CheckBox", "ChoicePicker", "Slider", "DateTimeInput"),
        *("Chart", "DataTable", "Kpi"),
    }
)
MAX_COMPONENTS, MAX_DATA_BYTES, MAX_TEXT, MAX_ACTION, MAX_CHARTS = 150, 64_000, 2000, 80, 4
# Told to the model in the result: an echo alone reads as "not answered" and it asks again.
SHOWN = "The person already sees this. Do not call this tool again: end your turn and wait."
MIN_OPTIONS, MAX_OPTIONS, MAX_OPTION_CHARS = 2, 5, 60
# Links, images, URLs and HTML: a rendered one could carry SLD data to another site.
# Defence in depth only; the web renders these fields as plain text.
UNSAFE_TEXT = re.compile(
    r"\]\(|!\[|//|\\\\|\bwww\.|\b[a-z][a-z0-9+.-]*:[/\\]|\bdata:|\bjavascript:|\bmailto:"
    r"|<\s*[a-z/!]"
    r"|^[ \t]{0,3}\[[^\]\n]*\]:"  # link reference definition: [ref]: target
    r"|\]\s*\[",  # reference-style link: [text][ref] or [text] [ref]
    re.IGNORECASE | re.MULTILINE,
)
_INVISIBLE = dict.fromkeys(map(ord, "\t\r\n\u200b\u200c\u200d\ufeff"))


def normalized(text: str) -> str:
    """The text as a renderer may read it: entities decoded, escapes dropped, no invisibles."""
    text = html.unescape(text)
    text = re.sub(r"\\(.)", r"\1", text)
    return unicodedata.normalize("NFKC", text.translate(_INVISIBLE))


def unsafe(text: str) -> bool:
    # Raw too: newlines matter to reference definitions, backslashes to UNC paths.
    return bool(UNSAFE_TEXT.search(text) or UNSAFE_TEXT.search(normalized(text)))


_ID_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")


class UiError(ValueError):
    """A payload the web could not draw; the message tells the agent how to fix it."""


def _fail(reason: str) -> NoReturn:
    raise UiError(f"invalid surface: {reason}")


def _valid_id(value: object) -> bool:
    return isinstance(value, str) and 0 < len(value) <= 64 and set(value) <= _ID_CHARS


def _references(component: dict[str, Any]) -> Iterator[object]:
    """Ids a component points at: child, trigger, content, children and tab children."""
    for key in ("child", "trigger", "content"):
        if key in component:
            yield component[key]
    children = component.get("children")
    if isinstance(children, list):
        yield from children
    elif isinstance(children, dict):
        yield children.get("componentId")
    tabs = component.get("tabs") or []
    for tab in tabs if isinstance(tabs, list) else [None]:
        yield tab.get("child") if isinstance(tab, dict) else None


def _strings(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _keys(value: object) -> Iterator[object]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from _keys(item)


def check_data_keys(model: object) -> None:
    """Data-model keys are plain identifiers, like component ids."""
    if not all(_valid_id(key) for key in _keys(model)):
        raise UiError("data keys are 1-64 letters, digits, _ or -")


def check_plain(*values: object) -> None:
    """Every string is plain text: no links, images, URLs or HTML anywhere."""
    for value in values:
        if any(unsafe(text) for text in _strings(value)):
            raise UiError("texts are plain: no links, images, URLs or HTML")


def _check_action(component: dict[str, Any]) -> None:
    action = component.get("action")
    if action is None:
        return
    event = action.get("event") if isinstance(action, dict) else None
    # Only events back to the assistant: local function calls (openUrl and the like) are refused.
    if not isinstance(event, dict) or set(action) != {"event"}:
        _fail("an action is {'event': {'name': ..., 'context': {...}}}")
    name = event.get("name")
    if not isinstance(name, str) or not 0 < len(name.strip()) <= MAX_ACTION:
        _fail(f"action names have 1-{MAX_ACTION} characters")


def check_components(components: list[dict[str, Any]]) -> None:
    if not 0 < len(components) <= MAX_COMPONENTS:
        _fail(f"send 1-{MAX_COMPONENTS} components")
    if not all(isinstance(component, dict) for component in components):
        _fail("each component is an object")
    ids = [component.get("id") for component in components]
    if not all(_valid_id(i) for i in ids) or len(set(ids)) != len(ids) or "root" not in ids:
        _fail("ids are unique, 1-64 letters, digits, _ or -, and one is 'root'")
    for component in components:
        if component.get("component") not in COMPONENTS:
            _fail(f"component {component.get('component')!r} is not in the catalog")
        if any(ref not in ids for ref in _references(component)):
            _fail(f"{component['id']} points at a component that does not exist")
        if any(len(text) > MAX_TEXT for text in _strings(component)):
            _fail(f"texts have at most {MAX_TEXT} characters")
        _check_action(component)
    if len(charts_in(components)) > MAX_CHARTS:
        _fail(f"a surface has at most {MAX_CHARTS} charts")


def charts_in(components: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [part for part in components if part.get("component") == "Chart"]


def check_payload(title: str, components: list[dict[str, Any]], data: dict | None) -> None:
    """Sizes first, so oversized input never reaches the text patterns."""
    if not 0 < len(title.strip()) <= MAX_ACTION:
        _fail(f"the title has 1-{MAX_ACTION} characters")
    check_components(components)
    if len(json.dumps(data or {})) > MAX_DATA_BYTES:
        _fail(f"the data model has at most {MAX_DATA_BYTES} bytes")
    check_data_keys(data or {})
    check_plain(title, components, data or {})


def check_spec(spec: dict) -> None:
    if len(json.dumps(spec)) > MAX_TEXT:
        raise UiError(f"a chart spec has at most {MAX_TEXT} characters")
    check_plain(spec)


def surface(title: str, components: list[dict[str, Any]], data: dict | None) -> dict:
    """One A2UI surface: create it, lay out its components and fill its data model."""
    check_payload(title, components, data)
    model = data or {}
    surface_id = uuid.uuid4().hex
    messages: list[dict[str, Any]] = [
        {"createSurface": {"surfaceId": surface_id, "catalogId": CATALOG_ID}},
        {"updateComponents": {"surfaceId": surface_id, "components": components}},
        {"updateDataModel": {"surfaceId": surface_id, "path": "/", "value": model}},
    ]
    return {
        "title": title.strip(),
        "messages": [{"version": PROTOCOL, **message} for message in messages],
    }


def choice(question: str, options: list[str]) -> dict[str, Any]:
    """A question the person answers with one click; the assistant waits for the next turn."""
    if len(question) > MAX_TEXT or len(options) > MAX_OPTIONS * 2:
        raise UiError(f"ask with a question and {MIN_OPTIONS}-{MAX_OPTIONS} short options")
    if any(len(option) > MAX_OPTION_CHARS * 2 for option in options):
        raise UiError(f"options have at most {MAX_OPTION_CHARS} characters")
    check_plain(question, options)
    cleaned = [option.strip() for option in options if option.strip()]
    too_long = any(len(option) > MAX_OPTION_CHARS for option in cleaned)
    if not MIN_OPTIONS <= len(cleaned) <= MAX_OPTIONS or too_long or not question.strip():
        raise UiError(f"ask with a question and {MIN_OPTIONS}-{MAX_OPTIONS} short options")
    return {"question": question.strip(), "options": cleaned, "status": SHOWN}
