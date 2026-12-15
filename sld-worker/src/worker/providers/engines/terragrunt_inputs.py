# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What a terragrunt module's terragrunt.hcl tells SLD: its backend and its inputs."""

from pathlib import Path
from typing import Any

import hcl2

from src.worker.helpers.hcl2_to_json import remove_interpolations
from src.worker.providers.hashicorp.templates import read_variables

CONFIG = "terragrunt.hcl"


def manages_backend(directory: Path) -> bool:
    """A module declaring its own remote_state/generate manages the backend itself:
    injecting SLD's backend "http" .tf would conflict."""
    config = directory / CONFIG
    try:
        text = config.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    return "remote_state" in text or "generate" in text


def discover_variables(directory: Path) -> dict[str, Any]:
    """variables.tf when the module has one, else the `inputs` of terragrunt.hcl."""
    if (directory / "variables.tf").is_file() or not (directory / CONFIG).is_file():
        return read_variables(directory)
    with (directory / CONFIG).open() as handle:
        inputs = remove_interpolations(hcl2.load(handle).get("inputs") or {})
    if not inputs:
        raise ValueError("Variable file not accessible")
    return {"variable": {name: {"default": value} for name, value in inputs.items()}}
