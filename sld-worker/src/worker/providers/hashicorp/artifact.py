# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import logging
import subprocess
from os import listdir
from os.path import isfile, join
from urllib.parse import urlparse, urlunparse

from src.worker.domain.entities.worker import RepoParams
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


def clone(params: RepoParams) -> dict:
    """Clone the stack repo into its private run dir; list the .tfvars it ships."""
    tfvars_files = []
    try:
        # The run's private dir IS the clone target (deterministic, secret-
        # seeded path, no os.chdir). fresh() wipes+recreates it (0700) so a
        # reused deterministic path never carries a previous run's content.
        base = fresh(params.run_identity)

        logging.info(f"Download git repo {params.git_repo} branch {params.branch}")

        # Inject the integration token for private https repos (no-op for
        # public/ssh). Never logged above (only params.git_repo is logged).
        clone_url = authed_repo_url(params.git_repo, params.git_token)
        result = subprocess.run(
            ["git", "clone", "--recurse-submodules", "--branch", params.branch, clone_url, base],
            shell=False,
            capture_output=True,
            encoding="utf8",
        )

        logging.info("Check if variable.tf file exist")

        tfvars_files = [f for f in listdir(base) if f.endswith(".tfvars") and isfile(join(base, f))]

        rc = result.returncode
        # Redact the token from git's error output so it never lands in the
        # stored task log / API response (git echoes the authed URL on errors).
        stderr = result.stderr or ""
        if params.git_token:
            stderr = stderr.replace(params.git_token, "***")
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
