# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Compose a stack from modules and save it in the workspace's repository.

Composing reads and answers; nothing is written. Saving is the person's own request:
the Terraform goes to a branch of its own, for review, and the stack is registered from
that branch under their name. A composition saved again replaces its own stack only.
"""

from collections.abc import Callable
from dataclasses import dataclass

from src.shared_kernel.domain.errors import ConflictError, ValidationFailedError
from src.stacks.application import stacks as use_cases
from src.stacks.application.dto import (
    ComposedModuleOut,
    CompositionOut,
    ModuleInputOut,
    ModuleOut,
    StackCreate,
    StackOut,
    StackUpdate,
)
from src.stacks.domain.composition import (
    TERRAFORM_VERSION,
    Composition,
    Module,
    render,
    unfilled,
)

Load = Callable[[str, str], Module]  # (source, version) -> the module, resolved
Push = Callable[[str, str, dict[str, str], str], None]  # branch, folder, files, message


@dataclass(frozen=True)
class Target:
    """Who saves, where, and how a stack is found and registered."""

    repo: object
    context: object
    find_project: Callable
    register: Callable
    git_repo: str
    push: Push


def module_out(module: Module) -> ModuleOut:
    inputs = sorted(module.inputs, key=lambda i: not i.required)
    return ModuleOut(
        source=module.source,
        version=module.version,
        official=module.official,
        description=module.description,
        inputs=[ModuleInputOut(**vars(i)) for i in inputs],
        outputs=list(module.outputs),
    )


def compose(spec: Composition, load: Load) -> CompositionOut:
    modules = {use.id: load(use.source, use.version) for use in spec.modules}
    pinned = [u.model_copy(update={"version": modules[u.id].version}) for u in spec.modules]
    spec = spec.model_copy(update={"modules": pinned})
    return CompositionOut(
        stack_name=spec.stack_name,
        official=all(m.official for m in modules.values()),
        spec=spec,
        modules=[
            ComposedModuleOut(
                id=u.id,
                source=u.source,
                version=u.version,
                official=modules[u.id].official,
                purpose=u.purpose,
            )
            for u in pinned
        ],
        files=render(spec, modules),
    )


def branch_of(stack_name: str) -> str:
    return f"cloudstack/{stack_name}"


def save(target: Target, composed: CompositionOut, project: str) -> StackOut:
    """Rights and names first, so a refusal leaves nothing in the repository."""
    spec, name = composed.spec, composed.stack_name
    branch = branch_of(name)
    if missing := unfilled(spec):
        raise ValidationFailedError(f"fill in: {', '.join(missing)}", "EMPTY_VARIABLES")
    use_cases.check_projects(target.context, target.find_project, [project])
    row = target.repo.named(name)
    if row is not None:
        use_cases.may_write(target.context, row)
        if (row.git_repo, row.branch) != (target.git_repo, branch):
            raise ConflictError("another stack has that name", "STACK_NAME_TAKEN")
    target.push(
        branch, spec.folder, composed.files, f"kiboUp Cloudstack AI: {name}\n\n{spec.summary}\n"
    )
    wiring = (target.repo, target.context, target.find_project, target.register)
    if row is None:
        return use_cases.create_stack(
            *wiring,
            StackCreate(
                name=name,
                git_repo=target.git_repo,
                branch=branch,
                project_path=spec.folder,
                tf_version=TERRAFORM_VERSION,
                description=spec.summary,
                projects=[project],
                requires_admin_approval=True,  # a person always decides what gets created
            ),
        )
    # Registered again: its variables may have changed.
    return use_cases.update_stack(*wiring, str(row.id), StackUpdate(description=spec.summary))


def review_url(git_repo: str, branch: str, base: str) -> str:
    """The page where a person reviews the branch; empty when the host has none."""
    web = git_repo.removesuffix(".git")
    if not web.startswith("https://"):
        return ""
    if web.startswith("https://github.com/"):
        return f"{web}/compare/{base}...{branch}?expand=1"
    source = branch.replace("/", "%2F")
    return f"{web}/-/merge_requests?scope=all&state=opened&source_branch={source}"
