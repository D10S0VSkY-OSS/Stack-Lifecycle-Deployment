# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints


def _blank_schedule_to_none(value):
    """Normalize an unset schedule to a real None.

    The dashboard can serialize an empty cron field as the literal "None"/"null"
    string (Jinja stringifies a missing value), which would otherwise be stored
    verbatim and later fail cron validation. Treat those sentinels — and empty
    strings — as "no schedule".
    """
    if isinstance(value, str) and value.strip().lower() in ("", "none", "null"):
        return None
    return value


# --- Constrained string types -------------------------------------------------
# Identifiers used in filesystem paths and shell-bound worker params: keep them
# to a safe charset (defense in depth against command/path injection).
Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$"
    ),
]
# Git ref (branch): may contain '/', '.', '-'. Empty allowed (use stack default).
GitRef = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=255, pattern=r"^[A-Za-z0-9._/-]*$")
]
# A file name (no path separators / shell metacharacters).
FileName = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=255, pattern=r"^[A-Za-z0-9._-]*$")
]
# A path within the repo (allows '/').
RepoPath = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^[A-Za-z0-9._/-]*$")
]
# Cron expression: validated for semantics elsewhere (croniter); keep length-bounded.
Cron = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
# Optional cron field: an unset/blank/"None"/"null" value normalizes to None
# (the BeforeValidator runs at field level, before the str|None union is tried).
OptionalCron = Annotated[Cron | None, BeforeValidator(_blank_schedule_to_none)]
# Free-form label for grouping/filtering deployments (safe, length-bounded charset).
Tag = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=50, pattern=r"^[A-Za-z0-9 _-]+$"
    ),
]
# Permissive trimmed string for response/base models (must serialize existing rows).
TrimmedStr = Annotated[str, StringConstraints(strip_whitespace=True)]


class DeployBase(BaseModel):
    # Response/base model: stays permissive so existing DB rows always serialize.
    name: TrimmedStr
    stack_name: TrimmedStr
    stack_branch: TrimmedStr | None = Field("", examples=[""])
    username: TrimmedStr
    squad: TrimmedStr
    environment: TrimmedStr
    variables: TrimmedStr
    tags: list[TrimmedStr] | None = None
    tf_version: TrimmedStr | None = None  # per-deployment override (null = stack default)
    webhook_url: TrimmedStr | None = None  # per-deployment lifecycle webhook


class DeployCreate(BaseModel):
    name: Name
    squad: Name
    stack_name: Name
    stack_branch: GitRef | None = Field("", examples=[""])
    environment: Name
    start_time: OptionalCron = Field(None, examples=["30 7 * * 0-4"])
    destroy_time: OptionalCron = Field(None, examples=["30 18 * * 0-4"])
    tfvar_file: FileName | None = Field("", examples=["terraform.tfvars"])
    project_path: RepoPath | None = Field("", examples=[""])
    variables: dict
    # Clone source: its stored secrets back the "unchanged" placeholders.
    source_deploy_id: int | None = Field(None, examples=[None])
    tags: list[Tag] | None = Field(None, examples=[["prod", "db"]])
    # Optional Terraform/IaC version override; blank/None uses the stack's version.
    tf_version: TrimmedStr | None = Field(None, examples=["1.6.5"])
    # Optional per-deployment webhook for lifecycle events.
    webhook_url: TrimmedStr | None = Field(None, examples=["https://hooks.example.com/sld"])


class Deploy(DeployBase):
    id: int
    task_id: TrimmedStr
    user_id: int

    model_config = ConfigDict(from_attributes=True)
