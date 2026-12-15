# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Permission catalogue (`resource:action`) and the built-in roles.

Custom roles may only pick from CATALOGUE. `*` is never assignable: only owners hold it.
"""

from collections.abc import Iterable
from dataclasses import dataclass

FULL_ACCESS = "*"

_ACTIONS: dict[str, tuple[str, ...]] = {
    "workspace": ("manage",),
    "members": ("read", "write"),
    "roles": ("read", "write"),
    "projects": ("read", "write"),
    "environments": ("read", "write"),
    "cloud-accounts": ("read", "write", "use"),
    "stacks": ("read", "write"),
    "deployments": ("read", "write", "plan", "apply", "destroy", "approve", "power"),
    "integrations": ("read", "write"),
    "clusters": ("read", "operate", "apply"),
    "branding": ("write",),
    "schedules": ("read", "write"),
    "workflows": ("read", "write", "run"),
    "governance": ("read", "write", "run", "enforce"),
    "scans": ("read", "run"),
    "budgets": ("read", "write"),
    "dashboards": ("read", "write"),
    "activity": ("read",),
    "assistant": ("use",),
    "api-keys": ("write",),
    "opa-policies": ("read", "write"),
}

CATALOGUE: frozenset[str] = frozenset(f"{r}:{a}" for r, acts in _ACTIONS.items() for a in acts)
READS: frozenset[str] = frozenset(p for p in CATALOGUE if p.endswith(":read"))
WRITES: frozenset[str] = CATALOGUE - READS


def _every(resource: str) -> frozenset[str]:
    return frozenset(f"{resource}:{a}" for a in _ACTIONS[resource])


_DEPLOY = frozenset(
    f"deployments:{a}" for a in ("read", "write", "plan", "apply", "destroy", "power")
)

# Today's capabilities (roles/domain/entities/roles.py) -> permissions; `admin` is the
# owner flag, not a permission set.
CAPABILITY_PERMISSIONS: dict[str, frozenset[str]] = {
    "manage_users": _every("members") | _every("roles") | {"api-keys:write"},
    "manage_stacks": _every("stacks"),
    # clusters:apply (any manifest, with the token's rights) is no system role's: owners
    # and custom roles only, as governance:enforce.
    "deploy": _DEPLOY
    | _every("schedules")
    | _every("workflows")
    | {"clusters:operate", "cloud-accounts:use"},
    "manage_integrations": _every("integrations"),
    # Enforcing a security policy changes cloud resources: owners, the v1 master and
    # custom roles given governance:enforce only, never a system role.
    "manage_security": _every("scans") | (_every("governance") - {"governance:enforce"}),
    "manage_billing": _every("budgets"),
    "read": READS,
}
ADMIN_CAPABILITY = "admin"
# What v1's master pages need in v2 terms (users, settings, integrations, activity).
V1_MASTER_PERMISSIONS: frozenset[str] = frozenset(
    {
        "members:read",
        "workspace:manage",
        "integrations:read",
        "integrations:write",
        "activity:read",
        "governance:enforce",
        "deployments:power",
    }
)


def permissions_of(capabilities: Iterable[str]) -> list[str]:
    """Union of the capabilities' permissions; unknown ones and `admin` add nothing."""
    found = (CAPABILITY_PERMISSIONS.get(c, frozenset()) for c in capabilities)
    return sorted(frozenset().union(*found))


@dataclass(frozen=True)
class SystemRole:
    key: str
    name: str
    description: str
    permissions: tuple[str, ...]
    # Read-only beats any other role the member holds, as the v1 auditor guard did.
    vetoes_writes: bool = False


def _system(key: str, name: str, description: str, *caps: str, veto=False) -> SystemRole:
    return SystemRole(key, name, description, tuple(permissions_of(caps)), veto)


_DEVOPS_CAPS = (
    "manage_users",
    "manage_stacks",
    "deploy",
    "manage_integrations",
    "manage_security",
    "manage_billing",
    "read",
)
SYSTEM_ROLES: tuple[SystemRole, ...] = (
    _system("devops", "DevOps", "Stacks, deployments, members and integrations", *_DEVOPS_CAPS),
    _system("developer", "Developer", "Deploy and read in their scope", "deploy", "read"),
    _system("service", "Service", "Service accounts and API keys", "deploy", "read"),
    _system("auditor", "Auditor", "Strictly read-only", "read", veto=True),
    # Read-only like the auditor, but only where bound (v1: its squads); never global.
    _system("viewer", "Viewer", "Read-only where bound", "read", veto=True),
    _system("finops", "FinOps", "Costs and budgets", "manage_billing", "read"),
)
SYSTEM_ROLE_KEYS = frozenset(r.key for r in SYSTEM_ROLES)
SUPERUSER_ROLE = "devops"  # v1's admin: the one role (besides owners) v1 calls superuser
READ_ONLY_ROLE = "auditor"  # the global read-only role: v1's all-squad shortcuts
