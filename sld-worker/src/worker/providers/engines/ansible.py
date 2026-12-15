# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Ansible playbooks with the ansible-core the worker image ships (/opt/ansible).

No state and no inverse: `plan` is check mode (`--check --diff`), `apply` runs the
playbook, and there is no destroy (a teardown is a playbook with `state: absent`).
Deploy variables are data, never templates: they are written as `!unsafe` YAML, so a
value holding `{{ lookup('pipe', ...) }}` stays text instead of running on the worker.
"""

import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from src.worker.domain.entities.worker import DeployParams, RepoParams
from src.worker.domain.interfaces.engine import Argv, EngineOptionsError, Workspace
from src.worker.providers.engines.outputs_file import read_outputs
from src.worker.security.workspace_files import read_inside, write_inside

ANSIBLE_BIN = Path("/opt/ansible/bin")
VARS_FILE = ".sld-ansible-vars.yml"
INVENTORY_FILE = ".sld-ansible-inventory.yml"
REQUIREMENTS = "requirements.yml"
ACTIONS = frozenset({"plan", "apply"})
TAG = re.compile(r"[A-Za-z0-9_.-]+")
# The SSH (VPS) account's server, as ssh_target resolved and pinned it for this run.
SERVER = {
    "ansible_host": "{{ lookup('env', 'SLD_SSH_HOST') }}",
    "ansible_port": "{{ lookup('env', 'SLD_SSH_PORT') }}",
    "ansible_user": "{{ lookup('env', 'SLD_SSH_USER') }}",
    "ansible_ssh_private_key_file": "{{ lookup('env', 'SLD_SSH_KEY_FILE') }}",
    "ansible_ssh_common_args": "-o UserKnownHostsFile={{ lookup('env', 'SLD_SSH_KNOWN_HOSTS') }}",
}
# Environment beats a repository's ansible.cfg: the host key is always checked.
SSH_ARGS = (
    "-F /dev/null -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes"
    " -o GlobalKnownHostsFile=/dev/null -o ControlMaster=auto -o ControlPersist=60s"
)


def _inside(path: str) -> str:
    if path.startswith("/") or ".." in path.split("/"):
        raise ValueError("must be a path inside the stack")
    return path


class AnsibleOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    playbook: str = "site.yml"
    inventory: str | None = None  # default: the SSH account's server as host `server`
    limit: str | None = None
    tags: list[str] = []

    @field_validator("playbook", "inventory")
    @classmethod
    def _paths(cls, path: str | None) -> str | None:
        return path if path is None else _inside(path)

    @field_validator("tags")
    @classmethod
    def _tags(cls, tags: list[str]) -> list[str]:
        if not all(TAG.fullmatch(t) for t in tags):
            raise ValueError("tags take letters, digits, '_', '.' and '-' only")
        return tags


def parse_options(raw: dict[str, Any]) -> AnsibleOptions:
    try:
        return AnsibleOptions(**raw)
    except ValidationError as err:
        raise EngineOptionsError(f"Invalid ansible options: {err}") from err


class _Unsafe(str):
    """A value Ansible never templates."""


yaml.SafeDumper.add_representer(_Unsafe, lambda d, s: d.represent_scalar("!unsafe", str(s)))


def _unsafe(value: Any) -> Any:
    """Every string value tagged `!unsafe`, nested ones included; keys stay names."""
    if isinstance(value, str):
        return _Unsafe(value)
    if isinstance(value, list):
        return [_unsafe(v) for v in value]
    if isinstance(value, dict):
        return {k: _unsafe(v) for k, v in value.items()}
    return value


class _AnyTag(yaml.SafeLoader):
    """Reads playbooks: `!vault`, `!unsafe` and other tags load as None."""


_AnyTag.add_multi_constructor("!", lambda _loader, _suffix, _node: None)


def _offered(value: Any) -> bool:
    """A default the form can send back unchanged: the form sends defaults as extra
    vars, so a template would arrive as text and a vaulted value (None) as null. Lists
    and maps stay out too: YAML aliases would multiply them when serialised."""
    if isinstance(value, str):
        return "{{" not in value and "{%" not in value
    return isinstance(value, bool | int | float)


def ssh_account(params: DeployParams) -> bool:
    secreto = params.secreto if isinstance(params.secreto, dict) else {}
    return bool(secreto.get("host") and secreto.get("private_key"))


class AnsibleEngine:
    name = "ansible"
    actions = ACTIONS

    def validate_options(self, options: dict[str, Any]) -> None:
        parse_options(options)

    def install(self, params: DeployParams) -> Path:
        """The image's ansible-core; the stack's version is not used (as cloudformation)."""
        if not (ANSIBLE_BIN / "ansible-playbook").is_file():
            raise EngineOptionsError("ansible-core is not installed on this worker")
        return ANSIBLE_BIN

    def write_state_config(self, params: DeployParams, workspace: Workspace) -> None:
        """Ansible keeps no state."""

    def write_variables(self, params: DeployParams, workspace: Workspace) -> None:
        variables = params.variables or {}
        # Extra vars beat everything: ansible_connection=local would run the play on
        # the worker, ansible_ssh_common_args would skip the pinned host key.
        settings = sorted(k for k in variables if str(k).lower().startswith("ansible_"))
        if settings:
            raise EngineOptionsError(f"Variables cannot set Ansible's own settings: {settings}")
        dump = yaml.safe_dump(_unsafe(variables), sort_keys=True)
        write_inside(workspace.run_root, workspace.path / VARS_FILE, dump)
        if parse_options(params.engine_options).inventory is None:
            hosts = {"server": SERVER} if ssh_account(params) else {}
            inventory = yaml.safe_dump({"all": {"hosts": hosts}}, sort_keys=False)
            write_inside(workspace.run_root, workspace.path / INVENTORY_FILE, inventory)

    def extra_env(self, params: DeployParams, workspace: Workspace) -> dict[str, str]:
        home = workspace.run_root / ".ansible"
        return {
            "ANSIBLE_HOME": str(home),
            "ANSIBLE_LOCAL_TEMP": str(home / "tmp"),
            "ANSIBLE_COLLECTIONS_PATH": str(home / "collections"),
            "ANSIBLE_ROLES_PATH": f"{workspace.path / 'roles'}:{home / 'roles'}",
            "ANSIBLE_HOST_KEY_CHECKING": "True",
            "ANSIBLE_SSH_ARGS": SSH_ARGS,
            "ANSIBLE_NOCOLOR": "1",
            "ANSIBLE_RETRY_FILES_ENABLED": "False",
            "PYTHONWARNINGS": "ignore:DSA is deprecated",  # cryptography, on every run
            "SLD_OUTPUTS_FILE": str(workspace.outputs_file or ""),
        }

    def commands(self, action: str, params: DeployParams, workspace: Workspace) -> list[Argv]:
        options = parse_options(params.engine_options)
        playbook = [
            str(workspace.binaries / "ansible-playbook"),
            "-i", options.inventory or INVENTORY_FILE,
            "-e", f"@{VARS_FILE}",
            *([f"--limit={options.limit}"] if options.limit else []),
            *([f"--tags={','.join(options.tags)}"] if options.tags else []),
            options.playbook,
        ]  # fmt: skip
        galaxy = [str(workspace.binaries / "ansible-galaxy"), "install", "-r", REQUIREMENTS]
        setup = [galaxy] if (workspace.path / REQUIREMENTS).is_file() else []
        by_action = {
            "plan": [*setup, [*playbook, "--check", "--diff"]],
            "apply": [*setup, playbook],
        }
        return by_action[action]

    def discover_variables(self, params: RepoParams, workspace: Workspace) -> dict[str, Any]:
        """The plain `vars` of each play (text, numbers, booleans), as defaults."""
        playbook = workspace.path / parse_options(params.engine_options).playbook
        if not playbook.is_file():
            return {"variable": {}}
        plays = yaml.load(read_inside(workspace.path, [playbook])[0], Loader=_AnyTag) or []
        found = {
            name: {"default": value}
            for play in plays if isinstance(play, dict) and isinstance(play.get("vars"), dict)
            for name, value in play["vars"].items() if _offered(value)
        }  # fmt: skip
        return {"variable": found}

    def outputs(
        self, params: DeployParams, workspace: Workspace, env: dict[str, str]
    ) -> dict[str, Any]:
        """What the playbook wrote, as one JSON object, to $SLD_OUTPUTS_FILE."""
        outputs = read_outputs(workspace.outputs_file) if workspace.outputs_file else {}
        if not isinstance(outputs, dict):
            raise ValueError("SLD_OUTPUTS_FILE must hold one JSON object")
        return outputs

    def estimate_cost(self, params: DeployParams, workspace: Workspace) -> None:
        return None

    def estimate_inputs(self, params: DeployParams, workspace: Workspace) -> list[dict[str, Any]]:
        return []
