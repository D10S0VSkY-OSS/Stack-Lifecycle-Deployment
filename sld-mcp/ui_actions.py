# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""UI actions of the SLD assistant: checked echoes the web runs from the tool result.

Nothing happens on the server: the web navigates, filters or switches the theme for the
person, who sees a card for each action. Destructive actions are never UI actions."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlencode

from ui import UiError, check_plain

# Pages of the web (`web/app/(app)`); mirrored in web/features/assistant/lib/app-routes.ts.
ROUTES = (
    "/", "/account", "/activity", "/clusters", "/finops", "/integrations", "/providers",
    "/policies", "/roles", "/settings", "/settings/appearance", "/settings/terminology",
    "/settings/views", "/users", "/users/pending",
    "/deploys", "/deploys/new", "/deploys/outputs", "/deploys/{id}",
    "/stacks", "/stacks/import", "/stacks/{id}", "/stacks/{id}/import-infra",
    "/schedules", "/schedules/{id}", "/scans", "/scans/{id}", "/tasks", "/tasks/{key}",
    "/workflows", "/workflows/new", "/workflows/{id}", "/workflows/runs/{id}", "/members",
    "/webhooks", "/create", "/blueprints", "/blueprints/{key}",
)  # fmt: skip
SEGMENTS = {
    "{id}": re.compile(r"^\d+$"),
    "{key}": re.compile(r"^[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}$"),
}
# The API's derived deployment kinds (sld-api-backend/src/deploy/domain/cloud.py).
CLOUDS = ("aws", "gcp", "azure", "kubernetes", "vsphere", "other")
ENGINES = (
    "terraform", "tofu", "terragrunt", "pulumi", "cloudformation", "cdk", "ansible", "helm",
    "kustomize",
)  # fmt: skip
STAGES = ("pending", "planning", "planned", "applying", "deployed", "failed", "destroyed")
PANELS = ("logs", "outputs", "resources")
THEMES = ("light", "dark")
# Buttons the assistant may point at; the person clicks them, never the assistant.
TARGETS = ("plan", "redeploy", "edit", "drift", "outputs", "resources", "destroy", "delete")
MAX_TEXT = 200


def _matches(route: str, parts: list[str]) -> bool:
    pattern = route.strip("/").split("/") if route != "/" else []
    if len(pattern) != len(parts):
        return False
    return all(SEGMENTS[p].match(v) if p in SEGMENTS else p == v for p, v in zip(pattern, parts))


def check_path(path: str) -> str:
    """An app page from ROUTES, with ids in place; no query, fragment or other site."""
    path = (path or "").strip()
    parts = path.strip("/").split("/") if path.strip("/") else []
    if not path.startswith("/") or not any(_matches(r, parts) for r in ROUTES):
        raise UiError(f"unknown page {path!r}; pick one of {', '.join(ROUTES)}")
    return "/" + "/".join(parts)


def _text(value: str | None, name: str) -> str | None:
    if value is None or value == "":
        return None
    if len(value) > MAX_TEXT:
        raise UiError(f"{name} is at most {MAX_TEXT} characters")
    check_plain(value)
    return value


def _one_of(value: str | None, allowed: tuple[str, ...], name: str) -> str | None:
    if value is None or value == "":
        return None
    if value not in allowed:
        raise UiError(f"{name} must be one of {', '.join(allowed)}")
    return value


def navigate(path: str, title: str | None = None) -> dict[str, Any]:
    return {"action": "navigate", "path": check_path(path), "title": _text(title, "title")}


def pick_deployment(rows: list[dict], deploy_id: int | None, name: str | None) -> dict:
    """The one visible deployment with that id, or that name (case-insensitive)."""
    if deploy_id is not None:
        found = [r for r in rows if r.get("id") == deploy_id]
    else:
        wanted = (name or "").strip().lower()
        found = [r for r in rows if str(r.get("name", "")).lower() == wanted]
    if len(found) != 1:
        raise UiError("no single visible deployment matches; call list_deployments first")
    return found[0]


def open_deployment(row: dict) -> dict[str, Any]:
    return navigate(f"/deploys/{row['id']}", str(row.get("name") or "")[:MAX_TEXT] or None)


def filter_deployments(
    status: str | None,
    environment: str | None,
    query: str | None,
    cloud: str | None = None,
    engine: str | None = None,
) -> dict[str, Any]:
    params = {
        "status": _one_of(status, STAGES, "status"),
        "env": _text(environment, "environment"),
        "q": _text(query, "query"),
        "cloud": _one_of(cloud, CLOUDS, "cloud"),
        "engine": _one_of(engine, ENGINES, "engine"),
    }
    search = urlencode({k: v for k, v in params.items() if v})
    return {"action": "navigate", "path": f"/deploys?{search}" if search else "/deploys"}


def open_panel(row: dict, panel: str) -> dict[str, Any]:
    _required(panel, PANELS, "panel")
    page = open_deployment(row)
    return {**page, "path": f"{page['path']}?panel={panel}"}


def toggle_theme(theme: str | None) -> dict[str, Any]:
    return {"action": "toggle_theme", "theme": _one_of(theme, THEMES, "theme")}


def highlight(target: str) -> dict[str, Any]:
    return {"action": "highlight", "target": _required(target, TARGETS, "target")}


def _required(value: str | None, allowed: tuple[str, ...], name: str) -> str:
    if not value:
        raise UiError(f"{name} is required")
    return _one_of(value, allowed, name) or value
