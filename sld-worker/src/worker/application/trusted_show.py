# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The plan read-back step runs nothing the tenant's repository controls.

The repository is never checked out for it: the work dir holds only the saved plan
and its lock file. Providers come from the lock file alone, only from the public
registries (or the operator's mirror, SLD_TF_PROVIDER_MIRROR), and `init
-lockfile=readonly` refuses any package whose hash is not in that lock. A CLI config
of our own replaces the user's and any repo-local `terraform.d`.

The lock file comes from the plan step, so before this step starts the dispatcher
admits it against its own allowlist (provider_allowlist.py) and, when it has one,
verifies its mirror (provider_mirror.py), which the job then sees read-only.
"""

import os
import re
from pathlib import Path

from src.worker.application.lock_file import LockedProvider, UnreadableLock, read_lock
from src.worker.application.policy_gate import PolicyRefused
from src.worker.application.provider_allowlist import ADDRESS

TRUSTED_REGISTRIES = frozenset({"registry.terraform.io", "registry.opentofu.org"})
MIRROR_ENV = "SLD_TF_PROVIDER_MIRROR"
PROVIDERS_FILE = "sld_providers.tf"
_VERSION = re.compile(r"^[0-9A-Za-z.+-]{1,64}$")  # written into our own HCL below
_ADDRESS = re.compile(ADDRESS)


def _untrusted(why: str) -> PolicyRefused:
    return PolicyRefused(f"POLICY_UNAVAILABLE: the plan's providers are not trusted ({why})")


def _provider(locked: LockedProvider) -> tuple[str, str]:
    address = locked.source
    if not _ADDRESS.match(address) or address.split("/")[0] not in TRUSTED_REGISTRIES:
        raise _untrusted(f"source {address[:80]!r}")
    if not _VERSION.match(locked.version) or not locked.hashes:
        raise _untrusted(f"{address} has no pinned version and hashes")
    return address, locked.version


def providers_of(lock_file: str) -> list[tuple[str, str]]:
    """(source, version) per provider of the lock; refuses anything else."""
    try:
        return [_provider(locked) for locked in read_lock(lock_file)]
    except UnreadableLock as error:
        raise _untrusted(str(error)) from error


def required_providers(providers: list[tuple[str, str]]) -> str:
    """A config that only names those providers (local names p0, p1...)."""
    lines = [
        f'    p{n} = {{ source = "{source}", version = "{version}" }}'
        for n, (source, version) in enumerate(providers)
    ]
    return "terraform {\n  required_providers {\n" + "\n".join(lines) + "\n  }\n}\n"


def mirror() -> str:
    return os.getenv(MIRROR_ENV, "").strip()


def cli_config(mirror_path: str) -> str:
    """Only where we say: the operator's mirror, else the registries in the lock."""
    if mirror_path:
        return f'provider_installation {{\n  filesystem_mirror {{\n    path = "{mirror_path}"\n  }}\n}}\n'
    return "provider_installation {\n  direct {}\n}\n"


def prepare(work_dir: Path, lock_file: str, cli_path: Path) -> None:
    """The read-back work dir: our provider list beside the plan, our CLI config apart.
    A plan with no providers has no lock file: nothing is installed then."""
    (work_dir / PROVIDERS_FILE).write_text(required_providers(providers_of(lock_file)))
    cli_path.write_text(cli_config(mirror()))


class ReadBackEngine:
    """The stack's engine, limited to a trusted init: our CLI config, hashes enforced."""

    actions = frozenset({"init_trusted"})

    def __init__(self, engine, cli_path: Path) -> None:
        self._engine, self._cli_path = engine, cli_path
        self.name = engine.name

    def commands(self, action: str, params, workspace) -> list[list[str]]:
        tool = str(workspace.binaries / self.name)
        init = [tool, "init", "-backend=false", "-lockfile=readonly", "-no-color", "-input=false"]
        return [init]

    def extra_env(self, params, workspace) -> dict[str, str]:
        return {"TF_CLI_CONFIG_FILE": str(self._cli_path), "TF_PLUGIN_CACHE_DIR": ""}

    def __getattr__(self, name: str):
        return getattr(self._engine, name)
