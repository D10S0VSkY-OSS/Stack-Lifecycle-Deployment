# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /workspaces/{ws}/stacks (v2)."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.shared_kernel.application.pagination import PageQuery
from src.shared_kernel.domain.clock import utc_iso
from src.stacks.domain.composition import Composition
from src.stacks.domain.icons import GalleryPath, StackIcon
from src.stacks.domain.stacks import GitRef, GitUrl, Name, RepoPath, Version

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
IacType = Literal[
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
ProjectRefs = list[str]


class StackCreate(BaseModel):
    model_config = _STRICT
    name: Name
    git_repo: GitUrl
    branch: GitRef = "main"
    project_path: RepoPath = ""
    iac_type: IacType = "terraform"
    tf_version: Version = "1.6.5"
    engine_options: dict[str, Any] = Field(default_factory=dict)
    description: str = Field(default="", max_length=2000)
    projects: ProjectRefs = Field(
        default_factory=list, max_length=100, description="ids or slugs; empty: every project"
    )
    tags: list[str] = Field(default_factory=list, max_length=50)
    icon_path: GalleryPath = ""
    icon: StackIcon | None = Field(default=None, description="none: the engine's logo")
    requires_admin_approval: bool = False


class StackUpdate(BaseModel):
    """Anything set here replaces the stored value; the variables are read again."""

    model_config = _STRICT
    git_repo: GitUrl | None = None
    branch: GitRef | None = None
    project_path: RepoPath | None = None
    iac_type: IacType | None = None
    tf_version: Version | None = None
    engine_options: dict[str, Any] | None = None
    description: str | None = Field(default=None, max_length=2000)
    projects: ProjectRefs | None = Field(default=None, max_length=100)
    tags: list[str] | None = Field(default=None, max_length=50)
    icon_path: GalleryPath | None = None
    icon: StackIcon | None = None
    requires_admin_approval: bool | None = None


class StackOut(BaseModel):
    id: str
    name: str
    git_repo: str
    branch: str | None
    project_path: str | None
    iac_type: str | None
    tf_version: str | None
    engine_options: dict[str, Any]
    description: str | None
    project_ids: list[str] = Field(description="empty: every project")
    tags: list[str] | None
    icon_path: str | None
    icon: str | None
    requires_admin_approval: bool
    variables: list[str]
    username: str | None
    created_at: str | None
    updated_at: str | None

    @classmethod
    def of(cls, row) -> StackOut:
        return cls(
            id=str(row.id),
            name=row.stack_name,
            git_repo=row.git_repo,
            branch=row.branch,
            project_path=row.project_path,
            iac_type=row.iac_type,
            tf_version=row.tf_version,
            engine_options=row.engine_options or {},
            description=row.description,
            project_ids=[str(p) for p in row.project_ids or []],
            tags=row.tags,
            icon_path=row.icon_path,
            icon=row.icon,
            requires_admin_approval=bool(row.requires_admin_approval),
            variables=list(row.var_list or []),
            username=row.username,
            created_at=_when(row.created_at),
            updated_at=_when(row.updated_at),
        )


class StackQuery(PageQuery):
    pass


def _when(moment) -> str | None:
    return None if moment is None else utc_iso(moment)


class BranchesOut(BaseModel):
    default: str
    branches: list[str]


class ReadmeOut(BaseModel):
    markdown: str = Field(description="README.md of the stack's folder, as committed")


class TfvarsOut(BaseModel):
    branch: str
    path: str
    files: list[str] = Field(description="names directly under path")


class VersionsOut(BaseModel):
    default: str = Field(description="the stack's version")
    versions: list[str]


class SourceRefsOut(BaseModel):
    default: str = Field(description="the remote's HEAD branch, else main or master")
    branches: list[str] = Field(description="the default first, then by name")
    tags: list[str]


class SourceStackOut(BaseModel):
    path: str = Field(description='"" = the repository root')
    iac_type: IacType
    version: str = Field(description="pinned in the repo, maybe a constraint; empty: none")
    tf_version: str = Field(description="terragrunt only: the terraform pin")
    clouds: list[str]
    pulumi_stacks: list[str] = Field(description="from Pulumi.<stack>.yaml files")
    runtime: str = Field(description="Pulumi's language runtime")
    suggested_name: str


class SourceStacksOut(BaseModel):
    ref: str
    stacks: list[SourceStackOut]


class ModuleSuggestionOut(BaseModel):
    cloud: str
    source: str
    purpose: str


class RepoModuleOut(BaseModel):
    source: str = Field(description="what a composition names")
    description: str
    required_inputs: list[str]
    optional_inputs: int


class ModuleInputOut(BaseModel):
    name: str
    type: str
    description: str
    required: bool


class ModuleOut(BaseModel):
    source: str
    version: str = Field(description="the exact release, or the branch or tag read")
    official: bool
    description: str
    inputs: list[ModuleInputOut] = Field(description="required ones first")
    outputs: list[str]


class ComposedModuleOut(BaseModel):
    id: str
    source: str
    version: str
    official: bool
    purpose: str


class CompositionOut(BaseModel):
    """A composition that was checked and could be saved as it is."""

    stack_name: str
    official: bool = Field(description="every module is an official one")
    spec: Composition = Field(description="the composition with its versions pinned")
    modules: list[ComposedModuleOut]
    files: dict[str, str] = Field(description="the Terraform it becomes, path -> text")


class CompositionSave(BaseModel):
    model_config = _STRICT
    spec: Composition
    project: str = Field(max_length=64, description="id or slug of the project that may use it")


class CompositionSaved(BaseModel):
    stack: StackOut
    branch: str
    review_url: str = Field(description="where the change is reviewed; empty: no web for it")


class MonorepoPut(BaseModel):
    model_config = _STRICT
    git_repo: GitUrl = Field(max_length=200)


class MonorepoOut(BaseModel):
    git_repo: str | None = Field(description="null: none chosen yet")
