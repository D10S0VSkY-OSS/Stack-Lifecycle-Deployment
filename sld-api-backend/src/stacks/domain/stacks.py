# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from src.stacks.domain.icons import StackIcon

# Permissive trimmed string for base/response models (must serialize existing rows).
TrimmedStr = Annotated[str, StringConstraints(strip_whitespace=True)]

# --- Constrained input types (defense in depth; these feed worker shell/paths) ---
Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$"
    ),
]
# Git remote URL: https://host/org/repo.git or git@host:org/repo.git. No shell metachars.
GitUrl = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=500, pattern=r"^[A-Za-z0-9@:/._-]+$"
    ),
]
GitRef = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=255, pattern=r"^[A-Za-z0-9._/-]*$")
]
Version = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=50, pattern=r"^[A-Za-z0-9._-]+$"
    ),
]
RepoPath = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^[A-Za-z0-9._/-]*$")
]


class StackBase(BaseModel):
    # Base/response model: permissive so existing rows always serialize.
    stack_name: TrimmedStr
    git_repo: TrimmedStr
    branch: TrimmedStr = "main"
    squad_access: list[str] = ["*"]
    iac_type: (
        Literal[
            "terraform",
            "tofu",
            "terragrunt",
            "cloudformation",
            "pulumi",
            "cdk",
            "ansible",
            "helm",
            "kustomize",
        ]
        | None
    ) = "terraform"
    # Tool version: terraform/tofu/terragrunt/pulumi/aws-cdk CLI; ignored by cloudformation.
    tf_version: TrimmedStr = "1.6.5"
    # Engine settings, validated by the worker when the stack is saved.
    engine_options: dict[str, Any] | None = {}
    tags: list[str] | None = []
    project_path: TrimmedStr | None = Field("", examples=[""])
    description: TrimmedStr
    icon_path: TrimmedStr | None = Field("", examples=[""])
    # A key of src/stacks/domain/icons.py; checked on input only (StackCreate).
    icon: str | None = None
    # Deployments de este stack requieren aprobación de admin antes del apply.
    requires_admin_approval: bool | None = False

    model_config = ConfigDict(str_strip_whitespace=True)


class StackCreate(StackBase):
    # Strict validation on input.
    stack_name: Name
    git_repo: GitUrl
    branch: GitRef = "main"
    tf_version: Version = "1.6.5"
    project_path: RepoPath | None = Field("", examples=[""])
    icon: StackIcon | None = None

    model_config = ConfigDict(str_strip_whitespace=True)


class Stack(StackBase):
    id: int
    task_id: TrimmedStr
    user_id: int

    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)
