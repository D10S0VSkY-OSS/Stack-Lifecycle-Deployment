# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Which account a deployment uses: the most specific binding of its provider wins.

A binding names a project (or, by explicit opt-in, every project) and an environment
(NULL = any environment). For a deployment in (project P, environment E):

    (P, E)  >  (P, any)  >  (all projects, E)  >  (all projects, any)

Nothing else widens: a binding with no project and no opt-in stands for v1's literal
squad "*" and only serves deployments of squad "*", exactly as v1 matched it. A squad
with no binding of its own never borrows another squad's account. Two bindings of one
provider on the same scope cannot exist (unique index). No binding: 409, never a
fallback.
"""

from collections.abc import Iterable
from typing import Protocol

from src.shared_kernel.domain.errors import ConflictError


class NoCloudAccountError(ConflictError):
    code = "NO_CLOUD_ACCOUNT"


class Binding(Protocol):
    project_id: object
    environment_id: object
    all_projects: bool


def covers(binding: Binding, project_id, environment_id) -> bool:
    project_ok = binding.all_projects or binding.project_id == project_id
    return project_ok and binding.environment_id in (None, environment_id)


def specificity(binding: Binding) -> int:
    return (0 if binding.all_projects else 2) + (1 if binding.environment_id else 0)


def pick[B: Binding](bindings: Iterable[B], project_id, environment_id) -> B:
    """project_id: the deployment's project, None for squad "*", or any value no
    binding holds (an unknown squad) so that only all-projects bindings cover it."""
    candidates = [b for b in bindings if covers(b, project_id, environment_id)]
    if not candidates:
        raise NoCloudAccountError("no cloud account is bound to this project and environment")
    return max(candidates, key=specificity)
