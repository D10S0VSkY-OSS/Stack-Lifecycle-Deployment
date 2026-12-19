# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Write one folder of a repository as a commit on its own branch, with the git CLI.

Nothing is checked out: blobs, tree and commit are built in a bare shallow clone under
git_cli's rules (admitted remote, one protocol, no hooks, no prompts, limits, token only
in the environment). The branch is never forced: if someone else moved it, it fails.
"""

import os
import shutil
import tempfile
from dataclasses import dataclass, replace

from src.shared_kernel.domain.errors import ForbiddenError, ValidationFailedError
from src.stacks.infrastructure.git_cli import CLONE_TIMEOUT, Remote, _run

PUSH_TIMEOUT = 60


@dataclass(frozen=True)
class Change:
    """Everything `folder` must hold (path inside it -> text), and who asked for it."""

    branch: str
    base: str  # what the branch starts from when it does not exist yet
    folder: str
    files: dict[str, str]
    message: str
    author: str


def _options(remote: Remote, change: Change) -> list[str]:
    """GitLab opens the merge request from the push itself; others ignore us politely
    only if we do not ask."""
    if remote.protocol != "https" or "://github.com" in remote.url:
        return []
    wanted = ("create", f"target={change.base}", f"title={change.message.splitlines()[0]}")
    return [part for option in wanted for part in ("-o", f"merge_request.{option}")]


def push(remote: Remote, change: Change, branch_exists: bool) -> bool:
    """True when a commit was pushed, False when the branch already held these files."""
    # The person's name only: their address is not for the git host.
    who = {"user.name": change.author, "user.email": "noreply@cloudstack.invalid"}
    remote = replace(remote, config={**remote.config, **who})
    home = tempfile.mkdtemp(prefix="sld-git-")
    repo, empty = os.path.join(home, "repo.git"), os.path.join(home, "empty")
    os.mkdir(empty)

    def git(*args: str, stdin: bytes = b"", timeout: int = 15) -> str:
        # An empty work tree: the index commands ask for one, no file is ever put there.
        place = ["-C", repo, f"--work-tree={empty}"]
        out, _ = _run([*place, *args], remote, home, timeout, stdin=stdin)
        return out.decode()

    start = change.branch if branch_exists else change.base
    clone = ["clone", "--bare", "--depth", "1", "--single-branch", "--no-tags", "--branch", start]
    try:
        _run([*clone, "--", remote.url, repo], remote, home, CLONE_TIMEOUT)
        git("read-tree", "HEAD")
        old = git("ls-files", "-z", "--", f"{change.folder}/")
        git("update-index", "--force-remove", "-z", "--stdin", stdin=old.encode())
        rows = []
        for path, text in sorted(change.files.items()):
            sha = git("hash-object", "-w", "--stdin", stdin=text.encode()).strip()
            rows.append(f"100644 {sha}\t{change.folder}/{path}\0")
        git("update-index", "-z", "--index-info", stdin="".join(rows).encode())
        tree = git("write-tree").strip()
        if tree == git("rev-parse", "HEAD^{tree}").strip():
            if branch_exists:
                return False
            commit = git("rev-parse", "HEAD").strip()
        else:
            commit = git("commit-tree", tree, "-p", "HEAD", "-F", "-",
                         stdin=change.message.encode()).strip()  # fmt: skip
        target = f"{commit}:refs/heads/{change.branch}"
        try:
            git("push", *_options(remote, change), "--", remote.url, target, timeout=PUSH_TIMEOUT)
        except ValidationFailedError as error:
            raise ForbiddenError(
                "the repository did not accept the change: check that the integration's token "
                "may write (GitLab: write_repository, Developer role or above)",
                "GIT_PUSH_REFUSED",
            ) from error
        return True
    finally:
        shutil.rmtree(home, ignore_errors=True)
