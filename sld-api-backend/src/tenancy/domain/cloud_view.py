# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""How deployments are shown: all together, or one tab per cloud provider.

The workspace sets a default; each member may override it for themselves.
"""

UNIFIED = "unified"
PER_PROVIDER = "per_provider"
CLOUD_VIEWS = (UNIFIED, PER_PROVIDER)


def effective_view(mine: str | None, workspace: str | None) -> str:
    """Mine, else the workspace's, else unified; an unknown stored value counts as unset."""
    return next((v for v in (mine, workspace) if v in CLOUD_VIEWS), UNIFIED)
