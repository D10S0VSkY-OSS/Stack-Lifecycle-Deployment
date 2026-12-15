# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What "Nuevo deployment" offers from a stack's repository (/api/v2).

Same rules as git discovery (git_hosts): https only, the host must be github.com or a
GitLab integration's, a pinned public address, and the workspace's token only for its
integration's exact origin. The stack is resolved first, so another workspace's id is a
404 before any token is read or any call made. Branches and tfvars use the workspace's
token, so they need integrations:read too (git_access); versions are public releases,
read without any token. The README is read like the stack form's sources (git_remotes
and git_cli: git:// only from trusted hosts, the token only for who reads integrations).
"""

from typing import Annotated

from fastapi import APIRouter, Path, Query

from src.shared_kernel.domain.errors import NotFoundError
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.shared_kernel.infrastructure.ttl_cache import TtlCache
from src.stacks.application import stack_repo, stack_source
from src.stacks.application import stacks as use_cases
from src.stacks.application.dto import BranchesOut, ReadmeOut, TfvarsOut, VersionsOut
from src.stacks.domain.stacks import GitRef
from src.stacks.infrastructure import git_cli, git_hosts, git_remotes
from src.stacks.infrastructure.http.git_access import host_for, integrations_of, public_github
from src.stacks.infrastructure.sql_stacks import SqlStacks
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere

router = APIRouter(
    prefix="/workspaces/{ws}/stacks/{stack_id}",
    tags=["Stacks"],
    responses=error_responses(401, 403, 404, 422, 502, 503),
)
Reader = Annotated[WorkspaceContext, requires_somewhere("stacks:read")]
StackRef = Annotated[str, Path(max_length=20, description="stack id")]
READMES = TtlCache(seconds=60, size=128)


def _stack_and_host(db, context: WorkspaceContext, stack_id: str):
    stack = use_cases.found(SqlStacks(db, context.workspace_id), context, stack_id)
    origin = git_hosts.origin_of(stack.git_repo)  # git:// or ssh: 422 BAD_URL
    return stack, host_for(db, context, stack_repo.provider_of(origin.host), stack.git_repo)


@router.get(
    "/branches",
    operation_id="list_stack_branches",
    summary="Branches of the stack's repository; default: the stack's branch",
)
def list_stack_branches(stack_id: StackRef, context: Reader, db: DbSession) -> BranchesOut:
    stack, host = _stack_and_host(db, context, stack_id)
    return BranchesOut(**stack_repo.branches(host, stack.git_repo, stack.branch or ""))


@router.get(
    "/tfvars",
    operation_id="list_stack_tfvars",
    summary="*.tfvars and *.tfvars.json files directly under a path of the stack's repository",
)
def list_stack_tfvars(
    stack_id: StackRef,
    context: Reader,
    db: DbSession,
    branch: Annotated[GitRef | None, Query(description="default: the stack's")] = None,
    path: Annotated[GitRef | None, Query(description="default: the stack's path")] = None,
) -> TfvarsOut:
    stack, host = _stack_and_host(db, context, stack_id)
    ref = branch or stack.branch or "main"
    folder = (stack.project_path or "") if path is None else path
    files = stack_repo.tfvars(host, stack.git_repo, ref, folder)
    return TfvarsOut(branch=ref, path=folder, files=files)


@router.get(
    "/versions",
    operation_id="list_stack_versions",
    summary="Engine versions to deploy with: the stack's first, then the latest releases",
)
def list_stack_versions(stack_id: StackRef, context: Reader, db: DbSession) -> VersionsOut:
    stack = use_cases.found(SqlStacks(db, context.workspace_id), context, stack_id)
    github = public_github()
    found = stack_repo.versions(github, stack.iac_type or "terraform", stack.tf_version or "")
    return VersionsOut(**found)


def _readme_text(remote, branch: str, folder: str) -> str | None:
    known = stack_source.refs(git_cli.ls_remote(remote))
    ref = stack_source.checked_ref(branch or known.default, known)
    texts = git_cli.tree_texts(remote, ref, stack_source.readme_rank(folder))
    return stack_source.readme(texts, folder)


@router.get(
    "/readme",
    operation_id="get_stack_readme",
    summary="README.md of the stack's folder at its branch (git, read-only, at most 256 KB)",
)
def get_stack_readme(stack_id: StackRef, context: Reader, db: DbSession) -> ReadmeOut:
    stack = use_cases.found(SqlStacks(db, context.workspace_id), context, stack_id)
    remote = git_remotes.admit(stack.git_repo, integrations_of(db, context))
    branch, folder = stack.branch or "", stack.project_path or ""
    token = "http.extraHeader" in remote.config
    key = (context.workspace_id, remote.url, token, branch, folder)
    text = READMES.get_or_make(key, lambda: _readme_text(remote, branch, folder))
    if text is None:
        raise NotFoundError("the stack's folder has no README.md under 256 KB")
    return ReadmeOut(markdown=text)
