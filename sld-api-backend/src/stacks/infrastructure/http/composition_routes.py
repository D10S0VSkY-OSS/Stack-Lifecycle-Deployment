# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Compose a stack from Terraform modules (/api/v2).

Reading modules and composing write nothing, so the assistant may do both for the person
(delegated_v2). Saving, and choosing the repository, are never in its reach: they ask for
the person's own session, and the activity log names that person.
"""

from functools import partial
from typing import Annotated

from fastapi import APIRouter, Query, status

from src.activity_logs.infrastructure.recorder import record
from src.integrations.infrastructure.safe_http import PinnedSession, UnsafeEndpoint
from src.shared_kernel.domain.errors import ConflictError, UnavailableError, ValidationFailedError
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.shared_kernel.infrastructure.ttl_cache import TtlCache
from src.stacks.application import compositions, module_sources, stack_source
from src.stacks.application.dto import (
    CompositionOut,
    CompositionSave,
    CompositionSaved,
    ModuleOut,
    ModuleSuggestionOut,
    MonorepoOut,
    MonorepoPut,
    RepoModuleOut,
)
from src.stacks.domain.composition import Composition, Source, Version
from src.stacks.domain.module_catalog import CATALOG
from src.stacks.domain.stacks import GitRef, GitUrl
from src.stacks.infrastructure import git_cli, git_push, git_remotes
from src.stacks.infrastructure.http.git_access import integrations_of
from src.stacks.infrastructure.http.routes import scoped_stacks, wiring
from src.stacks.infrastructure.sql_monorepos import SqlMonorepos
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires, requires_somewhere

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Stacks"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Writer = Annotated[WorkspaceContext, requires_somewhere("stacks:write")]
Manager = Annotated[WorkspaceContext, requires("workspace:manage")]
REGISTRY = "https://registry.terraform.io"
CACHE = TtlCache(seconds=120, size=128)


def registry(path: str) -> dict | None:
    """A registry path as JSON; None when it is not there."""

    def read():
        try:
            answer = PinnedSession(REGISTRY).request("GET", REGISTRY + path, timeout=15)
        except (UnsafeEndpoint, OSError) as error:
            raise UnavailableError("the Terraform registry does not answer") from error
        if answer.status_code == 404:
            return None
        if not answer.ok:
            raise UnavailableError(f"the Terraform registry answered {answer.status_code}")
        return answer.json()

    return CACHE.get_or_make(("registry", path), read)


def _tree(db, context: WorkspaceContext, url: str, ref: str) -> tuple[dict, str]:
    """(files, the branch or tag read) of a repository; none given: its default branch."""
    remote = git_remotes.admit(url, integrations_of(db, context))
    key = (context.workspace_id, remote.url, "http.extraHeader" in remote.config)

    def refs():
        return stack_source.refs(git_cli.ls_remote(remote))

    known = CACHE.get_or_make(("refs", *key), refs)
    ref = stack_source.checked_ref(ref or known.default, known)

    def read():
        return git_cli.tree_texts(remote, ref, module_sources.rank)

    return CACHE.get_or_make(("tree", *key, ref), read), ref


def _load(db, context: WorkspaceContext, source: str, version: str):
    if module_sources.from_registry(source):
        return module_sources.registry_module(registry, source, version)
    url, _ = module_sources.split(source)
    texts, ref = _tree(db, context, url, version)
    return module_sources.repo_module(texts, source, ref)


@router.get(
    "/module-catalog",
    operation_id="list_module_catalog",
    summary="Official Terraform modules to start from",
)
def list_module_catalog(context: Writer) -> list[ModuleSuggestionOut]:
    return [ModuleSuggestionOut(**vars(s)) for s in CATALOG]


@router.get(
    "/module-catalog/module",
    operation_id="describe_module",
    summary="Inputs and outputs of a module: an official one or a repository's",
)
def describe_module(
    source: Annotated[Source, Query(description="registry address or https repository")],
    context: Writer,
    db: DbSession,
    version: Annotated[Version, Query(description="release, tag or branch")] = "",
) -> ModuleOut:
    return compositions.module_out(_load(db, context, source, version))


@router.get(
    "/module-catalog/repository",
    operation_id="list_repository_modules",
    summary="Terraform modules of a repository",
)
def list_repository_modules(
    repo_url: Annotated[GitUrl, Query(description="https:// clone URL")],
    context: Writer,
    db: DbSession,
    ref: Annotated[GitRef, Query(description="branch or tag; empty: the default branch")] = "",
) -> list[RepoModuleOut]:
    texts, _ = _tree(db, context, repo_url, ref)
    return module_sources.repo_modules(texts, repo_url)


@router.post(
    "/stack-compositions/previews",
    operation_id="preview_composition",
    summary="Check a composition and see the Terraform it becomes; nothing is saved",
)
def preview_composition(data: Composition, context: Writer, db: DbSession) -> CompositionOut:
    return compositions.compose(data, partial(_load, db, context))


@router.post(
    "/stack-compositions",
    status_code=status.HTTP_201_CREATED,
    operation_id="save_composition",
    summary="Save a composition in the workspace's repository and publish it as a stack",
    responses=error_responses(409),
)
def save_composition(data: CompositionSave, context: Writer, db: DbSession) -> CompositionSaved:
    monorepo = SqlMonorepos(db, context.workspace_id).url()
    if not monorepo:
        raise ConflictError("choose the repository for new stacks first", "NO_MONOREPO")
    composed = compositions.compose(data.spec, partial(_load, db, context))
    remote = git_remotes.admit(monorepo, integrations_of(db, context))
    known = stack_source.refs(git_cli.ls_remote(remote))
    if not known.default:
        raise ValidationFailedError(
            "the repository is empty: create its first commit", "EMPTY_REPOSITORY"
        )

    def push(branch: str, folder: str, files: dict[str, str], message: str) -> None:
        change = git_push.Change(
            branch, known.default, folder, files, message, context.principal.username
        )
        if git_push.push(remote, change, branch in known.branches):
            record(db, context, [], f"Save Stack {composed.stack_name} in {monorepo} ({branch})")

    target = compositions.Target(
        scoped_stacks(db, context), context, *wiring(db, context), monorepo, push
    )
    stack = compositions.save(target, composed, data.project)
    record(db, context, [], f"Publish Stack {stack.name}")
    branch = compositions.branch_of(stack.name)
    url = compositions.review_url(monorepo, branch, known.default)
    return CompositionSaved(stack=stack, branch=branch, review_url=url)


@router.get(
    "/stack-monorepo",
    operation_id="get_stack_monorepo",
    summary="The repository where composed stacks are saved",
)
def get_stack_monorepo(context: Writer, db: DbSession) -> MonorepoOut:
    return MonorepoOut(git_repo=SqlMonorepos(db, context.workspace_id).url())


@router.put(
    "/stack-monorepo",
    operation_id="put_stack_monorepo",
    summary="Choose the repository where composed stacks are saved",
)
def put_stack_monorepo(data: MonorepoPut, context: Manager, db: DbSession) -> MonorepoOut:
    remote = git_remotes.admit(data.git_repo, integrations_of(db, context))
    git_cli.ls_remote(remote)  # readable, or it is refused here and not when saving
    SqlMonorepos(db, context.workspace_id).choose(data.git_repo)
    record(db, context, [], f"Choose stacks repository {data.git_repo}")
    return MonorepoOut(git_repo=data.git_repo)
