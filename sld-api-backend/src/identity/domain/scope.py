# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Casbin domains as paths: `{workspace}/{project}/{environment}`, ids only (design 3.2).

A binding uses `*` for "every project / environment"; a request uses `-` for "not about
one", so workspace-level actions match only workspace-wide bindings.
"""

import uuid

EVERY = "*"
NOT_ONE = "-"


def _segment(value: uuid.UUID | str | None, missing: str) -> str:
    return missing if value is None else str(value)


def binding_scope(workspace_id, project_id=None, environment_id=None) -> str:
    return "/".join(_segment(v, EVERY) for v in (workspace_id, project_id, environment_id))


def request_scope(workspace_id, project_id=None, environment_id=None) -> str:
    project = _segment(project_id, NOT_ONE)
    return f"{workspace_id}/{project}/{_segment(environment_id, NOT_ONE)}"


def role_scope(workspace_id) -> str:
    """Where a role's permissions apply: anywhere in its workspace."""
    return f"{workspace_id}/*"
