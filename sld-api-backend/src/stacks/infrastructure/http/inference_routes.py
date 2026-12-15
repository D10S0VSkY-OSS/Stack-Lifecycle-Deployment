# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What the stack form infers from a repository before the stack exists (/api/v2).

Same permission as saving a stack (stacks:write). The URL is admitted first
(git_remotes: https on allowed hosts, pinned; git:// only on trusted hosts), then git
reads it (git_cli: bare, shallow, no checkout, time and size limits). A ref must be one
the remote advertised. Answers are kept a minute, keyed by workspace and by whether
the workspace's token was used, so they never cross workspaces or callers' rights.
"""

from typing import Annotated

from fastapi import APIRouter, Query

from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.shared_kernel.infrastructure.ttl_cache import TtlCache
from src.stacks.application import stack_source
from src.stacks.application.dto import IacType, SourceRefsOut, SourceStacksOut, VersionsOut
from src.stacks.domain import tool_versions
from src.stacks.domain.stacks import GitRef, GitUrl
from src.stacks.infrastructure import git_cli, git_remotes
from src.stacks.infrastructure.http.git_access import integrations_of, public_github
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere

router = APIRouter(
    prefix="/workspaces/{ws}/stack-source",
    tags=["Stacks"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Writer = Annotated[WorkspaceContext, requires_somewhere("stacks:write")]
RepoUrl = Annotated[GitUrl, Query(description="https:// or git:// clone URL")]
Pin = Annotated[str, Query(pattern=tool_versions.PIN_PATTERN, description="version constraint")]
CACHE = TtlCache(seconds=60, size=256)


def _remote(db, context: WorkspaceContext, url: str):
    remote = git_remotes.admit(url, integrations_of(db, context))
    return remote, (context.workspace_id, remote.url, "http.extraHeader" in remote.config)


def _refs(remote, key) -> SourceRefsOut:
    return CACHE.get_or_make(("refs", *key), lambda: stack_source.refs(git_cli.ls_remote(remote)))


@router.get(
    "/refs",
    operation_id="list_source_refs",
    summary="Branches (default first) and tags of a repository, for the stack form",
)
def list_source_refs(repo_url: RepoUrl, context: Writer, db: DbSession) -> SourceRefsOut:
    remote, key = _remote(db, context, repo_url)
    return _refs(remote, key)


@router.get(
    "/stacks",
    operation_id="list_source_stacks",
    summary="Folders holding IaC at a branch or tag: engine, pinned version, clouds, name",
)
def list_source_stacks(
    repo_url: RepoUrl,
    ref: Annotated[GitRef, Query(description="branch or tag")],
    context: Writer,
    db: DbSession,
) -> SourceStacksOut:
    remote, key = _remote(db, context, repo_url)
    ref = stack_source.checked_ref(ref, _refs(remote, key))

    def read():
        texts = git_cli.tree_texts(remote, ref, stack_source.rank)
        return stack_source.stacks(texts, stack_source.repo_name(repo_url))

    found = CACHE.get_or_make(("stacks", *key, ref), read)
    return SourceStacksOut(ref=ref, stacks=found)


@router.get(
    "/versions",
    operation_id="list_engine_versions",
    summary="Releases of an engine, newest first; default: the pin resolved, else the newest",
)
def list_engine_versions(
    iac_type: Annotated[IacType, Query(description="IaC engine")], context: Writer, pin: Pin = ""
) -> VersionsOut:
    key = ("versions", context.workspace_id, iac_type, pin)
    return CACHE.get_or_make(key, lambda: stack_source.versions(public_github(), iac_type, pin))
