# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What a new deployment can pick from a stack's repository: branches, tfvars files
and engine versions. `host` is a git_hosts.GitHost (pinned, token only for its origin).
"""

import urllib.parse

from src.shared_kernel.domain.errors import ForbiddenError, NotFoundError, ValidationFailedError
from src.stacks.application.git_discovery import checked_ref, list_files, pages, project_of

TFVARS_SUFFIXES = (".tfvars", ".tfvars.json")
# Engine CLI -> the GitHub repository whose releases the worker downloads it from
# (sld-worker providers/hashicorp/download.py). CloudFormation has no version; CDK's
# CLI is not released there, so both offer only the stack's own version.
RELEASES = {
    "terraform": "hashicorp/terraform",
    "tofu": "opentofu/opentofu",
    "terragrunt": "gruntwork-io/terragrunt",
    "pulumi": "pulumi/pulumi",
}
MAX_VERSIONS = 30


def provider_of(host_name: str) -> str:
    """github.com is GitHub; any other https host can only be a GitLab integration's."""
    return "github" if host_name == "github.com" else "gitlab"


def _branch_rows(host, project: str) -> list | None:
    if host.provider == "github":
        return pages(host, f"/repos/{project}/branches", {})
    return pages(host, f"/projects/{urllib.parse.quote(project, safe='')}/repository/branches", {})


def branches(host, repo_url: str, stack_branch: str) -> dict:
    """{"default", "branches"}: the stack's branch when the repo has it, else the one
    GitLab flags as default, else the first (GitHub flags none on this listing)."""
    project = project_of(repo_url, host.provider)
    rows = _branch_rows(host, project)
    if rows is None:
        raise NotFoundError(f"no repository {project!r} the token can read")
    rows = [r for r in rows if isinstance(r, dict) and r.get("name")]
    names = sorted(r["name"] for r in rows)
    flagged = [r["name"] for r in rows if r.get("default")]
    ranked = [b for b in (stack_branch, *flagged, *names) if b in names]
    return {"default": ranked[0] if ranked else stack_branch, "branches": names}


def tfvars_in(paths: list[str], folder: str) -> list[str]:
    """Names of the tfvars files directly inside `folder` (a deployment names one file)."""
    folder = folder.strip("/")
    found = (path.rpartition("/") for path in paths)
    return sorted(
        name for parent, _, name in found if parent == folder and name.endswith(TFVARS_SUFFIXES)
    )


def tfvars(host, repo_url: str, branch: str, folder: str) -> list[str]:
    folder = checked_ref(folder.strip("/"))  # before any call
    return tfvars_in(list_files(host, repo_url, branch), folder)


def release_versions(rows) -> list[str]:
    """Published, non-prerelease release tags without their leading v."""
    tags = (
        r.get("tag_name", "")
        for r in rows or []
        if isinstance(r, dict) and not r.get("prerelease") and not r.get("draft")
    )
    return [t.removeprefix("v") for t in tags if t][:MAX_VERSIONS]


def versions(github, iac_type: str, current: str) -> dict:
    """{"default": the stack's version, "versions": it first, then the latest releases}.
    Releases are a hint: when GitHub refuses (rate limit) only the default is offered."""
    repo = RELEASES.get(iac_type or "terraform")
    try:
        rows = github.get(f"/repos/{repo}/releases", {"per_page": MAX_VERSIONS}) if repo else None
    except ForbiddenError, ValidationFailedError:  # unreachable or an error answer
        rows = None
    found = release_versions(rows if isinstance(rows, list) else [])
    listed = [current, *(v for v in found if v != current)] if current else found
    return {"default": current, "versions": listed}
