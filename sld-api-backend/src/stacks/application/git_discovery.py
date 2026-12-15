# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Find repositories and candidate stacks on GitHub or GitLab for a v2 import."""

import fnmatch
import re
import urllib.parse

from src.shared_kernel.domain.errors import NotFoundError, ValidationFailedError
from src.stacks.domain.iac_type import detect_iac_type

MAX_PAGES = 10
PER_PAGE = 100


def pages(host, path: str, params: dict) -> list:
    rows: list = []
    for page in range(1, MAX_PAGES + 1):
        batch = host.get(path, {**params, "per_page": PER_PAGE, "page": page})
        if batch is None:
            return rows if page > 1 else None
        rows.extend(batch if isinstance(batch, list) else [])
        if not isinstance(batch, list) or len(batch) < PER_PAGE:
            return rows
    return rows


# provider -> (namespace listings tried in order, row -> (name, full path, url, branch))
_REPOS = {
    "github": (
        ("/orgs/{ns}/repos", "/users/{ns}/repos"),
        lambda r: (r.get("name"), r.get("full_name"), r.get("clone_url"), r.get("default_branch")),
    ),
    "gitlab": (
        ("/groups/{ns}/projects?include_subgroups=true", "/users/{ns}/projects"),
        lambda r: (
            r.get("name"),
            r.get("path_with_namespace"),
            r.get("http_url_to_repo"),
            r.get("default_branch"),
        ),
    ),
}


def list_repos(host, namespace: str, pattern: str = "*") -> list[dict]:
    paths, fields = _REPOS[host.provider]
    ns = urllib.parse.quote(namespace.strip("/"), safe="")
    rows = next((r for p in paths if (r := _listing(host, p.format(ns=ns))) is not None), None)
    if rows is None:
        raise NotFoundError(f"no namespace {namespace!r} on {host.origin.host}")
    found = (_repo(*fields(r)) for r in rows if isinstance(r, dict))
    return [r for r in found if _matches(r, pattern or "*")]


def _listing(host, path: str):
    route, _, query = path.partition("?")
    return pages(host, route, dict(urllib.parse.parse_qsl(query)))


def _repo(name, path, url, branch) -> dict:
    return {
        "name": name or "",
        "path": path or "",
        "repo_url": url or "",
        "default_branch": branch or "main",
    }


def _matches(repo: dict, pattern: str) -> bool:
    leaf = repo["path"].rsplit("/", 1)[-1]
    return (
        pattern in ("", "*")
        or fnmatch.fnmatch(repo["name"], pattern)
        or fnmatch.fnmatch(leaf, pattern)
    )


SEGMENT = re.compile(r"^[A-Za-z0-9_.-]+$")
GITHUB_PROJECT = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def _plain_segments(text: str) -> bool:
    parts = text.split("/")
    return all(SEGMENT.match(p) and p not in (".", "..") for p in parts)


def project_of(repo_url: str, provider: str) -> str:
    """owner/repo on GitHub, group/.../project on GitLab: plain segments only, so the
    path never steers the API call (no "..", no encoded or reserved characters)."""
    path = urllib.parse.urlsplit(repo_url).path.strip("/").removesuffix(".git")
    if path.count("/") < 1:
        raise NotFoundError("the URL names no repository")
    shaped = GITHUB_PROJECT.match(path) if provider == "github" else True
    if not (shaped and _plain_segments(path)):
        raise ValidationFailedError("the repository path is not owner/repo", "BAD_URL")
    return path


def checked_ref(ref: str) -> str:
    """A branch or folder sent to the host: no empty, "." or ".." segment."""
    if ref and any(p in ("", ".", "..") for p in ref.split("/")):
        raise ValidationFailedError(f"bad git reference {ref!r}", "BAD_REF")
    return ref


def list_files(host, repo_url: str, branch: str) -> list[str]:
    project = project_of(repo_url, host.provider)
    branch = checked_ref(branch)
    if host.provider == "github":
        ref = urllib.parse.quote(branch, safe="")
        tree = host.get(f"/repos/{project}/git/trees/{ref}", {"recursive": "1"})
        entries = tree.get("tree") if isinstance(tree, dict) else None
    else:
        enc = urllib.parse.quote(project, safe="")
        params = {"ref": branch, "recursive": "true"}
        entries = pages(host, f"/projects/{enc}/repository/tree", params)
    if entries is None:
        raise NotFoundError(f"no repository {project!r} (or branch {branch!r}) the token can read")
    return [e.get("path", "") for e in entries if isinstance(e, dict) and e.get("type") == "blob"]


def candidate_stacks(paths: list[str]) -> list[dict]:
    """Every directory that directly holds IaC files, with its detected type."""
    folders: dict[str, set[str]] = {}
    for full in paths:
        parent, _, name = full.rpartition("/")
        folders.setdefault(parent, set()).add(name)
    found = ((d, detect_iac_type(d, names)) for d, names in folders.items())
    stacks = [
        {"path": d, "name": d.rsplit("/", 1)[-1] if d else "(root)", "iac_type": kind}
        for d, kind in found
        if kind
    ]
    return sorted(stacks, key=lambda s: s["path"])
