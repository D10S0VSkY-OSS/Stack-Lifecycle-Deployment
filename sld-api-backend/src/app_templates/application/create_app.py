# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Create an application: its repository, its code in it and its infra/ as a stack.

Everything that can be refused is checked before the repository exists. After that
nothing is deleted: the error names the repository and the step that failed.
"""

import logging
from collections.abc import Callable
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from src.app_templates.domain.app_template import APP_NAME, Repository, TemplateKey, render
from src.shared_kernel.domain.errors import ValidationFailedError
from src.stacks.application.dto import ProjectRefs, StackCreate, StackOut

logger = logging.getLogger(__name__)


class AppCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    template: TemplateKey
    name: str = Field(pattern=APP_NAME, description="of the repository and the service")
    owner: str = Field(
        default="",
        max_length=39,
        pattern=r"^[A-Za-z0-9-]*$",
        description="GitHub organization; empty: the account of the token",
    )
    private: bool = True
    projects: ProjectRefs = Field(
        default_factory=list, max_length=100, description="ids or slugs; empty: every project"
    )


class AppOut(BaseModel):
    repository_url: str
    stack: StackOut


class CodeHost(Protocol):
    def check(self) -> None:
        """Refuse a token that cannot create a repository with a workflow."""

    def create(self, owner: str, name: str, private: bool) -> Repository: ...

    def push(self, repository: Repository, files: dict[str, str], message: str) -> None: ...


def stack_of(data: AppCreate, clone_url: str = "https://github.com/x/x", branch: str = "main"):
    return StackCreate(
        name=f"gcp-{data.name}",
        git_repo=clone_url,
        branch=branch,
        project_path="infra",
        description=f"Infrastructure of {data.name}",
        projects=data.projects,
        tags=["app"],
        icon="gcp",
    )


def create_app(
    host: CodeHost,
    files: dict[str, str],
    register: Callable[[StackCreate], StackOut],
    data: AppCreate,
) -> AppOut:
    """The caller has checked that the stack may be registered."""
    host.check()
    repository = host.create(data.owner, data.name, data.private)
    step = "its code could not be uploaded"
    try:
        host.push(repository, render(files, data.name, repository), "Start the application")
        step = "its infra/ could not be registered as a stack"
        stack = register(stack_of(data, repository.clone_url, repository.branch))
    except Exception as error:
        logger.exception("app %s: %s", repository.full_name, step)
        raise ValidationFailedError(
            f"The repository {repository.web_url} was created, but {step}", "APP_INCOMPLETE"
        ) from error
    return AppOut(repository_url=repository.web_url, stack=stack)
