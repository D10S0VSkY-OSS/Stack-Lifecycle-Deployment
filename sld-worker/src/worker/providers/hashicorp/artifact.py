# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import logging
import os
import shutil
import subprocess
from os import listdir
from os.path import isfile, join
from urllib.parse import urlparse, urlunparse

from src.worker.domain.entities.worker import RepoParams
from src.worker.security.git_target import git_env
from src.worker.tasks.helpers.run_dir import fresh


def authed_repo_url(git_repo: str, token: str) -> str:
    """Inject an access token into an https git URL for private-repo cloning.

    Returns the URL unchanged when there is no token or it is not an https URL
    (ssh/public stay exactly as-is, so existing public clones are unaffected).
    The token is embedded as the userinfo, which git uses for HTTPS auth.
    """
    if not token or not git_repo:
        return git_repo
    parts = urlparse(git_repo)
    if parts.scheme != "https" or "@" in parts.netloc:
        return git_repo
    netloc = f"oauth2:{token}@{parts.netloc}"
    return urlunparse(parts._replace(netloc=netloc))


def _git(argv: list[str], urls: list[str]) -> subprocess.CompletedProcess:
    result = subprocess.run(
        argv,
        shell=False,
        capture_output=True,
        encoding="utf8",
        env={**os.environ, **git_env(urls)},
    )
    return result


def submodules(base: str, git_repo: str, result: subprocess.CompletedProcess):
    """Fetch the submodules the clone lists, once each of their hosts is checked.
    shortcut: one level only (nested submodules are not fetched), recurse if stacks need it."""
    if result.returncode != 0 or not os.path.isfile(join(base, ".gitmodules")):
        return result
    found = _git(["git", "config", "-f", join(base, ".gitmodules"), "--get-regexp", "url$"], [])
    urls = [line.split(" ", 1)[1] for line in found.stdout.splitlines() if " " in line]
    # ./ and ../ resolve against the stack's own (already checked) remote.
    urls = [u for u in urls if not u.startswith(("./", "../"))]
    return _git(["git", "-C", base, "submodule", "update", "--init"], [git_repo, *urls])


def escaping_links(base: str) -> list[str]:
    """Paths of symlinks in the clone that point outside it (to /proc, /etc, ...).
    Anything that reads the repo later would follow them, so the clone is refused."""
    root, found = os.path.realpath(base), []
    for folder, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d != ".git" or folder != base]
        for name in dirs + files:
            path = os.path.join(folder, name)
            if os.path.islink(path):
                target = os.path.realpath(path)
                if target != root and not target.startswith(root + os.sep):
                    found.append(os.path.relpath(path, base))
    return found


def clone(params: RepoParams) -> dict:
    """Clone the stack repo into its private run dir; list the .tfvars it ships."""
    tfvars_files = []
    try:
        # The run's private dir IS the clone target (deterministic, secret-
        # seeded path, no os.chdir). fresh() wipes+recreates it (0700) so a
        # reused deterministic path never carries a previous run's content.
        base = fresh(params.run_identity)

        logging.info(f"Download git repo {params.git_repo} branch {params.branch}")

        # The token goes only into the URL git uses, never into the log above.
        clone_url = authed_repo_url(params.git_repo, params.git_token)
        argv = ["git", "clone", "--branch", params.branch, "--", clone_url, base]
        result = submodules(base, params.git_repo, _git(argv, [params.git_repo]))

        tfvars_files = [f for f in listdir(base) if f.endswith(".tfvars") and isfile(join(base, f))]

        rc = result.returncode
        # Redact the token from git's error output so it never lands in the
        # stored task log / API response (git echoes the authed URL on errors).
        stderr = result.stderr or ""
        if params.git_token:
            stderr = stderr.replace(params.git_token, "***")
        outside = escaping_links(base) if rc == 0 else []
        if outside:
            shutil.rmtree(base, ignore_errors=True)
            rc, stderr = 1, f"the repository links outside itself: {', '.join(outside[:5])}"
        if rc != 0:
            return {
                "command": "git",
                "rc": rc,
                "tfvars": tfvars_files,
                "stdout": stderr,
            }
        return {
            "command": "git",
            "rc": rc,
            "tfvars": tfvars_files,
            "stdout": result.stdout,
        }
    except Exception as err:
        return {"command": "git", "rc": 1, "tfvars": tfvars_files, "stdout": str(err)}
