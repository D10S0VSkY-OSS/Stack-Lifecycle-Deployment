# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Provider versions SLD pins for a terraform or tofu stack (engine option
`provider_versions`), for repositories that leave a provider unpinned and that SLD
cannot change.

Every run inits with `--upgrade`, so an unpinned provider moves to each new release,
which the dispatcher's provider allowlist does not know yet. The pin is written as an
override file: terraform and tofu merge its `required_providers` entry by entry, so it
replaces the repository's own constraint for that provider, or declares one.

    {"provider_versions": {"hashicorp/aws": "4.67.0"}}

Exact versions only: the allowlist admits exact versions, so a range would float again.
"""

from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
)

from src.worker.domain.interfaces.engine import EngineOptionsError, Workspace
from src.worker.security.workspace_files import write_inside

PINS_FILE = "sld_provider_versions_override.tf"
# Rendered into HCL below, so both are strict: no quote, brace or newline can pass.
Source = Annotated[str, StringConstraints(pattern=r"^([a-z0-9.-]+/)?[a-z0-9_-]+/[a-z0-9_-]+$")]
Version = Annotated[str, StringConstraints(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$")]


class HashicorpOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider_versions: Annotated[dict[Source, Version], Field(max_length=32)] = {}

    @field_validator("provider_versions")
    @classmethod
    def one_source_per_local_name(cls, pins: dict[str, str]) -> dict[str, str]:
        names = [_local_name(source) for source in pins]
        if len(names) != len(set(names)):
            raise ValueError("two pinned sources share a provider type")
        return pins


def _local_name(source: str) -> str:
    return source.rsplit("/", 1)[1]  # terraform's default local name: the type


def options_of(raw: dict[str, Any]) -> HashicorpOptions:
    try:
        return HashicorpOptions.model_validate(raw or {})
    except ValidationError as error:
        raise EngineOptionsError(f"invalid terraform/tofu options: {error}") from error


def pins_override(options: HashicorpOptions) -> str:
    lines = [
        f'    {_local_name(source)} = {{ source = "{source}", version = "{version}" }}'
        for source, version in sorted(options.provider_versions.items())
    ]
    return "terraform {\n  required_providers {\n" + "\n".join(lines) + "\n  }\n}\n"


def write_pins(raw_options: dict[str, Any], workspace: Workspace) -> None:
    """The override file when the stack pins a provider; nothing otherwise."""
    options = options_of(raw_options)
    if options.provider_versions:
        pins = workspace.path / PINS_FILE
        write_inside(workspace.run_root, pins, pins_override(options))
