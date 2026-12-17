# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""An application to start from, and what its files say once it has a repository."""

from dataclasses import dataclass
from typing import Literal

TemplateKey = Literal["nextjs", "fastapi", "node_api", "static_site"]
# Also the Cloud Run service's name; every mark it fills takes it as plain text.
APP_NAME = r"^[a-z]([a-z0-9-]{0,47}[a-z0-9])?$"


@dataclass(frozen=True)
class Repository:
    id: int
    full_name: str  # owner/name
    clone_url: str
    web_url: str
    branch: str


def render(files: dict[str, str], name: str, repository: Repository) -> dict[str, str]:
    marks = {
        "__APP_NAME__": name,
        "__REPOSITORY_ID__": str(repository.id),
        "__BRANCH__": repository.branch,
    }
    filled = {}
    for path, text in files.items():
        for mark, value in marks.items():
            text = text.replace(mark, value)
        filled[path] = text
    return filled
