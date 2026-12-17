# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What can be scheduled: the actions each kind of target runs and what each one needs."""

PERMISSIONS = {
    "apply": "deployments:apply",
    "destroy": "deployments:destroy",
    "plan": "deployments:plan",
    "drift": "deployments:plan",
    "power_off": "deployments:power",
    "power_on": "deployments:power",
    "custodian": "governance:run",
    "security_scan": "scans:run",
}
# Protection applies to changes only: a protected deployment can be powered off and on,
# never destroyed.
GUARDED = frozenset({"apply", "destroy"})
# An account's id is unique per provider only, so the kind says which one it is.
SCAN_KINDS = {
    "aws": "scan_account",
    "gcp": "scan_gcp",
    "azure": "scan_azure",
    "kubernetes": "scan_kubernetes",
}
# What each kind of target can run: an action never reaches another kind's path.
ACTIONS_OF_KIND = {
    "deploy": frozenset({"apply", "destroy", "plan", "drift", "power_off", "power_on"}),
    "policy": frozenset({"custodian"}),
    **dict.fromkeys(SCAN_KINDS.values(), frozenset({"security_scan"})),
}


def fits_target(target_kind: str | None, action: str | None) -> bool:
    return action in ACTIONS_OF_KIND.get(target_kind or "", frozenset())
