# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from pydantic import BaseModel, constr

# The capability vocabulary — the OPA-style primitives a role grants. Keep in
# sync with the dashboard role editor.
CAPABILITIES = [
    "admin",  # full access (implies everything)
    "manage_users",
    "manage_stacks",
    "deploy",
    "manage_integrations",
    "manage_security",
    "manage_billing",
    "read",
]

# Built-in roles: key -> label + capabilities. Seeded on startup if missing.
BUILTIN_ROLES = [
    {
        "key": "owner",
        "label": "Owner",
        "capabilities": ["admin"],
        "description": "Full platform administrator.",
    },
    {
        "key": "admin",
        "label": "Administrator",
        "capabilities": [
            "manage_users",
            "manage_stacks",
            "deploy",
            "manage_integrations",
            "manage_security",
            "manage_billing",
            "read",
        ],
        "description": "Manage deployments, stacks, integrations and the platform.",
    },
    {
        "key": "developer",
        "label": "Developer",
        "capabilities": ["deploy", "read"],
        "description": "Deploy and read within their squad(s).",
    },
    {
        "key": "service",
        "label": "Service account",
        "capabilities": ["deploy", "read"],
        "description": "Bots and API clients.",
    },
    {
        "key": "viewer",
        "label": "Viewer",
        "capabilities": ["read"],
        "description": "Read-only within their squad(s).",
    },
    {
        "key": "auditor",
        "label": "Auditor",
        "capabilities": ["manage_security", "read"],
        "description": "Read-only across everything; security scans.",
    },
    {
        "key": "finops",
        "label": "FinOps",
        "capabilities": ["manage_billing", "read"],
        "description": "Costs and budgets oversight.",
    },
]


class RoleBase(BaseModel):
    key: constr(strip_whitespace=True, min_length=2, max_length=50, pattern=r"^[A-Za-z0-9_-]+$")
    label: constr(strip_whitespace=True, min_length=1, max_length=80)
    description: str | None = None
    capabilities: list[str] = []


class RoleCreate(RoleBase):
    pass


class RoleUpdate(BaseModel):
    label: constr(strip_whitespace=True, min_length=1, max_length=80) | None = None
    description: str | None = None
    capabilities: list[str] | None = None
