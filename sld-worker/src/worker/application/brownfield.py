# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Brownfield import: import {} blocks in, generated HCL out (terraform family)."""

import re

from src.worker.domain.entities.worker import DeployParams
from src.worker.domain.interfaces.engine import Workspace
from src.worker.providers import remote_state
from src.worker.security.workspace_files import write_inside

_ADDRESS = re.compile(r'^[A-Za-z0-9_."\[\]\-/]+$')
# The id allowlist excludes $ { } % and newlines, so HCL interpolations (${...} /
# %{...}, evaluated even inside escaped quotes) can't be injected.
_ID = re.compile(r"^[A-Za-z0-9._:/+=@\-]+$")


def state_has_resources(params: DeployParams) -> bool:
    return remote_state.state_has_resources(params.state_key, params.state_token)


def _block(raw: dict) -> str:
    address = str(raw.get("address") or "").strip()
    resource_id = str(raw.get("id") or "").strip()
    if not _ADDRESS.fullmatch(address) or not _ID.fullmatch(resource_id):
        raise ValueError(f"invalid import block: {raw}")
    return f'import {{\n  to = {address}\n  id = "{resource_id}"\n}}\n'


def write_import_blocks(params: DeployParams, workspace: Workspace) -> str:
    """Write imports.tf into the run dir; inputs are allowlisted against HCL injection."""
    blocks = [_block(raw) for raw in params.import_blocks or []]
    if not blocks:
        return "no import blocks"
    write_inside(workspace.run_root, workspace.path / "imports.tf", "\n".join(blocks))
    return f"{len(blocks)} import block(s) written"


def generated_config(workspace: Workspace) -> str | None:
    """generated.tf of `plan -generate-config-out`. Terragrunt runs terraform in its
    cache copy of the module, so look under .terragrunt-cache as well."""
    found = workspace.path / "generated.tf"
    if not found.is_file():
        found = next(workspace.path.glob(".terragrunt-cache/**/generated.tf"), found)
    if not found.is_file():
        return None
    return found.read_text(encoding="utf-8", errors="ignore")
