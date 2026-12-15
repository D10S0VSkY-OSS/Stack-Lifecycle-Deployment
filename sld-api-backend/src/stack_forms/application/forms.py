# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Use cases of the stack form: read it, save it, check deploy values with it."""

from __future__ import annotations

from typing import Any, Protocol

from src.stack_forms.domain.form_schema import derive, overlay_of, reconcile
from src.stack_forms.domain.values import check_values


class FormStore(Protocol):
    def get(self, stack_id: int) -> dict[str, Any] | None: ...

    def save(self, stack_id: int, overlay: dict[str, Any], username: str) -> None: ...


def variables_of(stack: Any) -> dict[str, Any]:
    """Variables parsed from variables.tf on the stack's last git sync."""
    return (getattr(stack, "var_json", None) or {}).get("variable") or {}


def stack_form(store: FormStore, stack: Any) -> dict[str, Any]:
    return reconcile(store.get(stack.id), variables_of(stack))


def save_form(store: FormStore, stack: Any, edits: dict[str, Any], username: str) -> dict:
    """Stores the edits once reconciled: bad widgets fall back, secrets are dropped."""
    variables = variables_of(stack)
    store.save(stack.id, overlay_of(reconcile(edits, variables), variables), username)
    return stack_form(store, stack)


def variable_errors(
    store: FormStore,
    stack: Any,
    values: dict[str, Any] | None,
    has_tfvars: bool,
    kept: frozenset[str] = frozenset(),
) -> list[str]:
    return check_values(stack_form(store, stack), values or {}, has_tfvars, kept)


def preview_form(var_json: dict[str, Any]) -> dict[str, Any]:
    """The form a stack would get, from a freshly parsed variables.tf."""
    return derive(var_json.get("variable") or {})
