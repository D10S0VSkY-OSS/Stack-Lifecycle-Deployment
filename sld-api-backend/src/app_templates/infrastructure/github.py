# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Create repositories on github.com with an integration's token (git_hosts: pinned)."""

import time

from src.app_templates.domain.app_template import Repository
from src.shared_kernel.domain.errors import ConflictError, ForbiddenError, ValidationFailedError
from src.stacks.infrastructure.git_hosts import GitHost

NEEDED = {"repo", "workflow"}
ATTEMPTS = 5  # GitHub answers before the first commit of a new repository is readable


class GitHubRepositories:
    def __init__(self, host: GitHost) -> None:
        self._host = host
        self._login = ""

    def _ask(self, method: str, path: str, body: dict | None = None) -> dict:
        response = self._host.request(method, path, json=body)
        if not response.ok:
            raise ValidationFailedError(
                f"GitHub answered {response.status_code} to {method} {path}", "GIT_HOST"
            )
        return response.json()

    def check(self) -> None:
        response = self._host.request("GET", "/user")
        if not response.ok:
            raise ForbiddenError("GitHub refuses the integration's token", "GIT_TOKEN")
        self._login = response.json()["login"]
        # Only classic tokens list their scopes; a fine-grained one fails when it is used.
        scopes = response.headers.get("X-OAuth-Scopes")
        missing = NEEDED - {s.strip() for s in scopes.split(",")} if scopes else set()
        if missing:
            raise ForbiddenError(
                f"the GitHub token lacks the scopes: {', '.join(sorted(missing))}", "GIT_TOKEN"
            )

    def create(self, owner: str, name: str, private: bool) -> Repository:
        mine = owner.lower() in ("", self._login.lower())
        path = "/user/repos" if mine else f"/orgs/{owner}/repos"
        # auto_init: the git data API refuses a repository without commits.
        body = {"name": name, "private": private, "auto_init": True}
        response = self._host.request("POST", path, json=body)
        if response.status_code == 422:
            raise ConflictError("GitHub has a repository with that name", "REPOSITORY_NAME_TAKEN")
        if not response.ok:
            raise ForbiddenError(
                f"GitHub answered {response.status_code}: the token may not create repositories"
                f" in {owner or self._login}",
                "GIT_TOKEN",
            )
        made = response.json()
        return Repository(
            id=made["id"],
            full_name=made["full_name"],
            clone_url=made["clone_url"],
            web_url=made["html_url"],
            branch=made["default_branch"],
        )

    def _first_commit(self, repo: str, branch: str) -> str:
        for attempt in range(ATTEMPTS):
            response = self._host.request("GET", f"{repo}/git/ref/heads/{branch}")
            if response.ok:
                return response.json()["object"]["sha"]
            time.sleep(attempt)
        raise ValidationFailedError("the new repository has no commit yet", "GIT_HOST")

    def push(self, repository: Repository, files: dict[str, str], message: str) -> None:
        """One commit on the default branch holding every file."""
        repo = f"/repos/{repository.full_name}"
        parent = self._first_commit(repo, repository.branch)
        tree = [
            {"path": path, "mode": "100644", "type": "blob", "content": text}
            for path, text in files.items()
        ]
        # No base_tree: the README that GitHub wrote is replaced by the template's.
        made = self._ask("POST", f"{repo}/git/trees", {"tree": tree})
        commit = self._ask(
            "POST",
            f"{repo}/git/commits",
            {"message": message, "tree": made["sha"], "parents": [parent]},
        )
        ref = f"{repo}/git/refs/heads/{repository.branch}"
        self._ask("PATCH", ref, {"sha": commit["sha"]})
