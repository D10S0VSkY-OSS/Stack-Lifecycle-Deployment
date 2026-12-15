# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A stack's source in /api/v2: its declared variables and git discovery for imports.

Discovery runs on GitHub or GitLab (git_hosts: https only, allowed hosts, a pinned
public address, the token only for its integration's exact origin). It needs
stacks:write and integrations:read across the workspace, since it browses with the
workspace's token (v1: masters only).
"""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query

from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.stack_forms.domain.secrets import mask_defaults, sensitive_names
from src.stacks.application import git_discovery
from src.stacks.application import stacks as use_cases
from src.stacks.domain.variable_metadata import MetadataProcessor
from src.stacks.infrastructure.http.git_access import host_for
from src.stacks.infrastructure.sql_stacks import SqlStacks
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires, requires_somewhere

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Stacks"],
    responses=error_responses(401, 403, 404, 422, 502, 503),
)
Reader = Annotated[WorkspaceContext, requires_somewhere("stacks:read")]
Importer = Annotated[WorkspaceContext, requires("stacks:write")]
StackRef = Annotated[str, Path(max_length=20, description="stack id")]
Text = Annotated[str | None, Query(max_length=300)]
Provider = Annotated[Literal["github", "gitlab"], Query(description="git host")]


@router.get(
    "/stacks/{stack_id}/variables",
    operation_id="get_stack_variables",
    summary="Variables a stack declares, sensitive defaults masked",
)
def get_stack_variables(stack_id: StackRef, context: Reader, db: DbSession) -> dict[str, Any]:
    row = use_cases.found(SqlStacks(db, context.workspace_id), context, stack_id)
    variables = (row.var_json or {}).get("variable") or {}
    masked = mask_defaults(variables, sensitive_names(row.var_json or {}))
    return MetadataProcessor(masked).add_metadata()


@router.get(
    "/git-repos",
    operation_id="discover_git_repos",
    summary="Repositories of a GitHub or GitLab namespace, optionally matching a pattern",
)
def discover_git_repos(
    context: Importer,
    db: DbSession,
    namespace: Annotated[str, Query(min_length=1, max_length=200, description="owner or group")],
    provider: Provider = "gitlab",
    host: Annotated[Text, Query(description="self-hosted git server")] = None,
    pattern: Annotated[Text, Query(description="repo names to keep, with *")] = "*",
) -> list[dict[str, str]]:
    git = host_for(db, context, provider, host)
    return git_discovery.list_repos(git, namespace, pattern or "*")


@router.get(
    "/git-trees",
    operation_id="discover_git_stacks",
    summary="Candidate stacks (IaC directories at any depth) in a repository",
)
def discover_git_stacks(
    context: Importer,
    db: DbSession,
    repo_url: Annotated[str, Query(max_length=500, description="clone URL")],
    provider: Provider = "gitlab",
    branch: Annotated[str, Query(max_length=200, description="git branch")] = "main",
) -> dict[str, Any]:
    git = host_for(db, context, provider, repo_url)
    stacks = git_discovery.candidate_stacks(git_discovery.list_files(git, repo_url, branch))
    return {"repo_url": repo_url, "branch": branch, "has_token": bool(git.token), "stacks": stacks}
