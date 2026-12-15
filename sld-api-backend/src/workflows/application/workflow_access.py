# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Who may save and run a workflow (v2), asked through Casbin.

A workflow lives in a project; a stack step may deploy as another project (its
`squad`). Saving needs workflows:write in the workflow's project and in every step's
project; running needs workflows:run there and, for every stack step, the deployment
permission of the run's action in that step's project. A squad that maps to no
project of the workspace is refused. Checked again on every run and retry, since
rights change after a definition is stored.
"""

from src.shared_kernel.domain.errors import ForbiddenError, ValidationFailedError
from src.tenancy.application.guards import require
from src.workflows.application.definition import normalize, squad_errors, validate

DEPLOY_PERMISSION = {
    "plan": "deployments:plan",
    "apply": "deployments:apply",
    "destroy": "deployments:destroy",
}


def _may(context, permission: str, project_id) -> bool:
    return project_id is not None and context.allows(permission, project_id)


def check_definition(
    context, definition: dict, squad: str, stack_visible, project_of, reference_errors
) -> None:
    """reference_errors(variables): output references the author may not read."""
    environments = definition.get("environments", {})

    def stack_error(name: str) -> str | None:
        return None if stack_visible(name) else f"stack {name} is not available to you"

    errors = validate(environments, stack_error)
    errors += squad_errors(
        environments, squad, lambda s: _may(context, "workflows:write", project_of(s))
    )
    errors += [
        f"{key}: {problem}"
        for key, node in environments.items()
        for problem in reference_errors(node.get("variables") or {})
    ]
    if errors:
        raise ValidationFailedError("; ".join(errors), "INVALID_WORKFLOW")


def with_targets(specs: dict, keys) -> dict:
    """The steps of keys plus the stack step each rollback among them destroys, from
    the full node map. A rollback whose target is not in the map raises LookupError:
    it is a denial, never a fallback to the run's own project."""
    chosen = {k: specs[k] or {} for k in keys if k in specs}
    for node in list(chosen.values()):
        if node.get("kind") == "rollback":
            target = node.get("target")
            if target not in specs:
                raise LookupError(f"rollback target {target!r} is not a step of this run")
            chosen[target] = specs[target] or {}
    return chosen


def _needs(steps: dict, own_squad: str, action: str) -> set[tuple[str, str]]:
    """(permission, squad) pairs: each stack step's action, a rollback's destroy."""
    pairs = set()
    for node in steps.values():
        kind = node.get("kind", "stack")
        if kind == "stack":
            pairs.add((DEPLOY_PERMISSION[action], node.get("squad") or own_squad))
        if kind == "rollback":
            target = steps[node.get("target")]
            pairs.add(("deployments:destroy", target.get("squad") or own_squad))
    return pairs


def check_steps(context, specs: dict, own_squad: str, action: str, project_of, keys=None) -> None:
    """The deployment permission each step of keys (default: all) uses, wherever it
    deploys; rollback targets are resolved against the whole map of specs."""
    try:
        steps = with_targets(specs, specs.keys() if keys is None else keys)
    except LookupError as missing:
        raise ForbiddenError(str(missing), "PERMISSION_DENIED") from None
    for permission, squad in sorted(_needs(steps, own_squad, action)):
        if not _may(context, permission, project_of(squad)):
            raise ForbiddenError(f"missing permission {permission} for a step", "PERMISSION_DENIED")


def check_run(context, workflow, action: str, project_of) -> dict:
    """The normalised nodes of a runnable workflow, once the caller may run all of it."""
    require(context, "workflows:run", workflow.project_id)
    environments = (workflow.definition or {}).get("environments", {})
    if not environments:
        raise ValidationFailedError("the workflow has no steps", "EMPTY_WORKFLOW")
    check_steps(context, normalize(environments), workflow.squad, action, project_of)
    return environments


def check_decision(context, run, node) -> None:
    """Approve or reject a gate: a named approver, or an approver of the project."""
    require(context, "workflows:run", run.project_id)
    approvers = (node.spec or {}).get("approvers") or []
    named = not approvers or context.principal.username in approvers
    if not (named or context.allows("deployments:approve", run.project_id)):
        raise ForbiddenError("you are not an approver of this step", "PERMISSION_DENIED")
