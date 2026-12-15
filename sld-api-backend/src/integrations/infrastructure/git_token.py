# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Resolve a git access token for a deploy from the stored integrations.

Given a stack's git repository URL and the deploy squad, find a github/gitlab
integration whose host and squad scope match, and return its decrypted token so
the worker can clone a private repo. Defensive by design: any problem returns an
empty string, so the deploy path behaves exactly as before for public repos.
"""

from sqlalchemy.orm import Session

from src.integrations.domain.git_access import host_of, lends_token
from src.integrations.infrastructure import repositories as crud


def resolve_git_token(db: Session, git_repo: str, squad: str) -> str:
    try:
        repo_host = host_of(git_repo)
        if not repo_host:
            return ""
        for integ in crud.get_all_integrations(db):
            if lends_token(integ, repo_host, squad):
                creds = crud.get_decrypted_credentials(db, integ.id)
                if creds and creds.get("token"):
                    return creds["token"]
        return ""
    except Exception:
        return ""
