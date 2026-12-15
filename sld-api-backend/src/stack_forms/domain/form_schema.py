# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The deploy form of a stack: derived from its variables, overlaid with edits.

A form is JSON-shaped: `{"version", "customized", "sections": [{id, title,
fields: [names]}], "fields": {name: Field}}`. Only the overlay (what a person
chose: order, sections, labels, widgets, options…) is stored; kind, sensitivity
and status are read from the variables every time, so a refresh of the stack
never needs to touch the stored form.
"""

from __future__ import annotations

from typing import Any

from src.stack_forms.domain.legacy_layout import legacy_sections, placement
from src.stack_forms.domain.variable_kinds import (
    STRING,
    WIDGETS,
    allowed_values,
    kind_of,
    pattern_of,
    subfields,
)

VERSION = 1
UNASSIGNED = "unassigned"
DEFAULT_SECTION = "variables"
# What a person may change; everything else is derived.
EDITABLE = (
    "widget",
    "label",
    "help",
    "options",
    "default",
    "required",
    "pattern",
    "visible_when",
    "env_defaults",
)


def _default_widget(kind: str, sensitive: bool, options: list[str]) -> str:
    if sensitive and kind == STRING:
        return "password"
    if options and "select" in WIDGETS[kind]:
        return "select"
    return WIDGETS[kind][0]


def derive_field(name: str, variable: dict[str, Any]) -> dict[str, Any]:
    """The form field a variables.tf declaration gets before anyone edits it."""
    default = variable.get("default")
    kind = kind_of(variable.get("type"), default)
    sensitive = bool(variable.get("sensitive"))
    options = allowed_values(variable.get("validation"))
    return {
        "kind": kind,
        "widget": _default_widget(kind, sensitive, options),
        "label": name,
        "help": str(variable.get("description") or ""),
        "options": options,
        "default": None if sensitive else default,
        "required": "default" not in variable,
        "pattern": pattern_of(variable.get("validation")),
        "visible_when": None,
        "env_defaults": {},
        "sensitive": sensitive,
        "subfields": subfields(variable.get("type")),
        "status": "ok",
    }


def _declaration(variable: Any) -> dict[str, Any]:
    """A parsed variable; a bare value (some engines) is read as its default."""
    if isinstance(variable, dict):
        return variable
    return {} if variable is None else {"default": variable}


def derive(variables: dict[str, Any]) -> dict[str, Any]:
    """The form before anyone edits it: sections from legacy description
    metadata when present, else one section in declaration order."""
    declared = {name: _declaration(v) for name, v in variables.items()}
    fields = {name: derive_field(name, v) for name, v in declared.items()}
    placed = {n: p for n, v in declared.items() if (p := placement(v.get("description")))}
    for name, where in placed.items():
        fields[name]["help"] = where.help
    loose = [name for name in fields if name not in placed]
    default = [{"id": DEFAULT_SECTION, "title": "Variables", "fields": loose}] if loose else []
    sections = [*legacy_sections(placed), *default]
    return {"version": VERSION, "customized": False, "sections": sections, "fields": fields}


def _overlaid(base: dict[str, Any], edits: dict[str, Any]) -> dict[str, Any]:
    field = {**base, **{k: edits[k] for k in EDITABLE if k in edits}}
    if field["widget"] not in WIDGETS[field["kind"]]:
        field["widget"] = base["widget"]
    if field["sensitive"]:  # a secret never lives in the form, nor rules that probe it
        field.update(
            default=None, env_defaults={}, pattern=base["pattern"], options=base["options"]
        )
    return field


def _removed(edits: dict[str, Any]) -> dict[str, Any]:
    field = derive_field("", {})
    field.update({k: edits[k] for k in EDITABLE if k in edits}, status="removed")
    return {**field, "kind": "any", "widget": "json", "required": False}


def _fields(overlay: dict[str, Any], variables: dict[str, Any]) -> dict[str, Any]:
    edits = overlay.get("fields") or {}
    fields = {}
    for name, variable in variables.items():
        base = derive_field(name, _declaration(variable))
        fields[name] = _overlaid(base, edits[name]) if name in edits else {**base, "status": "new"}
    gone = {name: _removed(e) for name, e in edits.items() if name not in variables}
    return {**fields, **gone}


def _sections(overlay: dict[str, Any], fields: dict[str, Any]) -> list[dict[str, Any]]:
    placed: set[str] = set()
    sections = []
    for section in overlay.get("sections") or []:
        names = [n for n in section.get("fields", []) if n in fields and n not in placed]
        placed.update(names)
        sections.append({**section, "fields": names})
    loose = [name for name in fields if name not in placed]
    if loose:
        sections.append({"id": UNASSIGNED, "title": "Unassigned", "fields": loose})
    return _merge_unassigned(sections)


def _merge_unassigned(sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A stored Unassigned section and the newly found variables become one."""
    unassigned = [s for s in sections if s["id"] == UNASSIGNED]
    if len(unassigned) < 2:
        return sections
    names = [n for s in unassigned for n in s["fields"]]
    kept = [s for s in sections if s["id"] != UNASSIGNED]
    return [*kept, {**unassigned[0], "fields": names}]


def reconcile(overlay: dict[str, Any] | None, variables: dict[str, Any]) -> dict[str, Any]:
    """The saved form over the current variables: new ones land in Unassigned,
    vanished ones stay flagged `removed`, never dropped."""
    if not overlay:
        return derive(variables)
    fields = _without_secret_conditions(_fields(overlay, variables))
    sections = _sections(overlay, fields)
    return {"version": VERSION, "customized": True, "sections": sections, "fields": fields}


def _without_secret_conditions(fields: dict[str, Any]) -> dict[str, Any]:
    """A condition on a sensitive field would reveal it through what shows (or is
    required), so such conditions are dropped."""
    secret = {name for name, f in fields.items() if f.get("sensitive")}
    for field in fields.values():
        if (field.get("visible_when") or {}).get("field") in secret:
            field["visible_when"] = None
    return fields


def overlay_of(form: dict[str, Any], variables: dict[str, Any]) -> dict[str, Any]:
    """What gets stored: sections plus, per field, only what differs from the
    derivation, so later variables.tf changes (defaults, options) still show."""
    derived = derive(variables)["fields"]
    fields = {}
    for name, field in (form.get("fields") or {}).items():
        base = derived.get(name, {})
        fields[name] = {k: field[k] for k in EDITABLE if k in field and field[k] != base.get(k)}
    return {"version": VERSION, "sections": form.get("sections") or [], "fields": fields}
