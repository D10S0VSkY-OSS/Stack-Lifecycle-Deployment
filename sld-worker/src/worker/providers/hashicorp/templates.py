# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Files the terraform family needs: SLD http backend, tfvars, and variable discovery."""

import json
import logging
from pathlib import Path
from typing import Any

import hcl
from jinja2 import Template

from src.worker.domain.entities.worker import DeployParams
from src.worker.domain.interfaces.engine import Workspace
from src.worker.helpers.hcl2_to_json import convert_to_json
from src.worker.providers import remote_state
from src.worker.security.workspace_files import write_inside

_BACKEND = Template("""
        terraform {
          backend "http" {
            address = "{{ rm_base }}/terraform_state/{{deploy_state}}"
            lock_address = "{{ rm_base }}/terraform_lock/{{deploy_state}}"
            lock_method = "PUT"
            unlock_address = "{{ rm_base }}/terraform_lock/{{deploy_state}}"
            unlock_method = "DELETE"
            {% if rm_token %}username = "sld"
            password = "{{ rm_token }}"{% endif %}
          }
        }
        """)


def write_backend(params: DeployParams, workspace: Workspace) -> None:
    content = _BACKEND.render(
        deploy_state=params.state_key,
        rm_token=remote_state.token(params.state_token),
        rm_base=remote_state.base_url(),
    )
    name = f"{params.stack_name}-{params.name}-{params.environment}.tf"
    write_inside(workspace.run_root, workspace.path / name, content)


def write_tfvars(params: DeployParams, workspace: Workspace) -> None:
    tfvars = workspace.path / f"{params.name}.tfvars.json"
    write_inside(workspace.run_root, tfvars, json.dumps(params.variables))


def read_variables(directory: Path) -> dict[str, Any]:
    """Parse variables.tf (HCL1 first, HCL2 as fallback). Raise ValueError with a
    message for the user when the file is missing, empty or invalid."""
    file_hcl = directory / "variables.tf"
    try:
        with file_hcl.open() as fp:
            hcl_data = hcl.load(fp)
    except OSError as err:
        raise ValueError("Variable file not accessible") from err
    except ValueError as err:
        logging.warning("hclv1 cannot read variables.tf (%s); trying hcl2", err)
        try:
            return {"variable": convert_to_json(str(file_hcl))}
        except Exception as err2:
            raise ValueError(
                f"Syntax error in variable file(check with terraform validate): {err2}"
            ) from err2
    if not hcl_data.get("variable"):
        raise ValueError("Variable file is empty, not iterable")
    return hcl_data
