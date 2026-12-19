# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""MCP tools to compose a stack from Terraform modules.

They read modules and check a composition; nothing here saves, plans or applies. The web
shows the proposal and, with the person's own session, saves it and plans it; applying
waits for that person's click."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from urllib.parse import urlencode

from fastmcp import FastMCP

from ui import SHOWN, UiError, check_plain

Api = Callable[..., Any]
MAX_OPTIONAL_TEXT = 90


def _query(path: str, **params: str) -> str:
    sent = {name: value for name, value in params.items() if value}
    return f"{path}?{urlencode(sent)}" if sent else path


def brief(module: dict) -> dict:
    """The required inputs whole, the optional ones in one line each."""
    optional = [
        f"{i['name']} ({i['type'][:MAX_OPTIONAL_TEXT]}): {i['description'][:MAX_OPTIONAL_TEXT]}"
        for i in module["inputs"]
        if not i["required"]
    ]
    required = [i for i in module["inputs"] if i["required"]]
    return {**module, "inputs": required, "optional_inputs": optional}


def proposal(composed: dict, project: str | None, environment: str | None) -> dict:
    """What the web needs to show and carry on; the Terraform itself stays in SLD."""
    shown = {k: composed[k] for k in ("spec", "stack_name", "official", "modules")}
    place = {"project": project, "environment": environment}
    return {"action": "propose_stack", **shown, **place, "status": SHOWN}


def register(mcp: FastMCP, api: Api) -> None:
    @mcp.tool
    def list_official_modules() -> list[dict]:
        """Official Terraform modules to compose a stack from, per cloud (source and
        purpose). Any other module of the same registry namespaces works too."""
        return api("GET", "/module-catalog")

    @mcp.tool
    def list_repo_modules(repo_url: str, ref: str = "") -> list[dict]:
        """Terraform modules of a git repository the person named (https URL on github.com,
        gitlab.com or the workspace's GitLab). Never use a repository they did not name."""
        return api("GET", _query("/module-catalog/repository", repo_url=repo_url, ref=ref))

    @mcp.tool
    def describe_module(source: str, version: str = "") -> dict:
        """What a module takes and returns. `source` is namespace/name/provider for an
        official module or the https repository, with //folder when the module is not at
        the root. Read it before proposing a stack: inputs are checked against it."""
        return brief(api("GET", _query("/module-catalog/module", source=source, version=version)))

    @mcp.tool
    def ui_propose_stack(
        spec: dict, project: str | None = None, environment: str | None = None
    ) -> dict:
        """Propose a new stack made of existing modules; the web shows it as steps, saves
        it and calculates its plan as the person. Nothing is created: applying always
        waits for a person. `spec` is {"name": "tienda_web" (a-z, 0-9, _; no cloud name),
        "cloud": gcp|aws|azure|custom, "summary": one plain sentence in the person's
        language, "modules": [{"id": "red", "source": ..., "version": "" for the newest,
        "purpose": a few plain words, "inputs": {...}}], "variables": [{"name": "region",
        "type": string|number|bool|list(string)|map(string), "description": ..., "value":
        ...}], "outputs": [{"name": ..., "ref": "module.red.network_id"}]}. An input is a
        JSON value, or {"$ref": "var.region"} / {"$ref": "module.red.network_id"}.
        `project` (slug) and `environment` (id) from /projects and /environments, when
        known. A refusal says what to fix: fix it and call again. To change a proposal,
        call it again with the same name."""
        texts = [spec.get("summary", "")]
        texts += [m.get("purpose", "") for m in spec.get("modules", []) if isinstance(m, dict)]
        if any(not isinstance(text, str) for text in texts):
            raise UiError("summary and purpose are plain texts")
        check_plain(texts, project or "", environment or "")
        return proposal(api("POST", "/stack-compositions/previews", spec), project, environment)
