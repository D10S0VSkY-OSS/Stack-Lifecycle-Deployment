# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The dispatcher's provider allowlist: the only providers a gated read-back installs.

The plan step writes the lock file, so its hashes prove nothing on their own. Before
the read-back starts, every provider of that lock must be on this list, at an allowed
version, with at least one allowed `h1:`/`zh:` hash. The file is the operator's:

    providers:
      registry.terraform.io/hashicorp/aws:
        "6.75.0": ["zh:...", "h1:..."]

SLD_TF_PROVIDER_ALLOWLIST: unset = the shipped default, a path = that file, `off` =
no check (logged as a warning). Missing, unreadable or empty: gated applies refused.
"""

import logging
from pathlib import Path
from typing import Annotated

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.worker.application.lock_file import LockedProvider, UnreadableLock, read_lock
from src.worker.application.policy_gate import PolicyRefused

log = logging.getLogger(__name__)
DEFAULT_FILE = Path(__file__).resolve().parents[3] / "config" / "provider-allowlist.yaml"
OFF = "off"
MAX_FILE_BYTES = 256 * 1024
ADDRESS = r"^[a-z0-9.-]+/[a-z0-9_-]+/[a-z0-9_-]+$"

Source = Annotated[str, StringConstraints(pattern=ADDRESS, max_length=200)]
Version = Annotated[str, StringConstraints(pattern=r"^[0-9][0-9A-Za-z.+-]{0,63}$")]
Hash = Annotated[str, StringConstraints(pattern=r"^(h1|zh):[A-Za-z0-9+/=]{1,88}$")]
Hashes = Annotated[list[Hash], Field(min_length=1, max_length=64)]
Versions = Annotated[dict[Version, Hashes], Field(min_length=1, max_length=32)]


class ProviderTrustSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SLD_TF_")
    provider_allowlist: str = ""  # "" = DEFAULT_FILE
    provider_mirror: str = ""  # a packed filesystem mirror on the docker host


class _AllowlistFile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    providers: Annotated[dict[Source, Versions], Field(min_length=1, max_length=64)]


Allowlist = dict[str, dict[str, frozenset[str]]]  # source -> version -> hashes


def refused(why: str) -> PolicyRefused:
    return PolicyRefused(f"PROVIDER_NOT_ALLOWED: {why}")


class _NoAliases(yaml.SafeLoader):
    """No anchors or aliases: a small file must not expand into a huge one."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            raise yaml.YAMLError("aliases are not allowed")
        return super().compose_node(parent, index)


def parse(text: str) -> Allowlist:
    """YAML or JSON (JSON is YAML); ValueError when over the limits or malformed."""
    if len(text.encode()) > MAX_FILE_BYTES:
        raise ValueError("the allowlist is over the size limit")
    try:
        data = _AllowlistFile.model_validate(yaml.load(text, Loader=_NoAliases))  # noqa: S506
    except (yaml.YAMLError, ValidationError) as error:
        raise ValueError(f"the allowlist is not valid: {str(error)[:300]}") from error
    return {
        source: {version: frozenset(hashes) for version, hashes in versions.items()}
        for source, versions in data.providers.items()
    }


def load(path: Path) -> Allowlist:
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("the allowlist is over the size limit")
    return parse(path.read_text())


def configured(settings: ProviderTrustSettings) -> Allowlist | None:
    """The operator's allowlist; None only when explicitly `off`. Refuses otherwise."""
    choice = settings.provider_allowlist.strip()
    if choice.lower() == OFF:
        log.warning("SLD_TF_PROVIDER_ALLOWLIST=off: gated read-backs install any provider")
        return None
    try:
        return load(Path(choice) if choice else DEFAULT_FILE)
    except (OSError, ValueError) as error:  # the detail is the operator's, not the task's
        log.error("provider allowlist unusable: %s", error)
        raise refused("no usable provider allowlist") from error


def refusal(allowlist: Allowlist, provider: LockedProvider) -> str | None:
    versions = allowlist.get(provider.source, {})
    allowed = versions.get(provider.version, frozenset())
    if not versions:
        return f"{provider.source[:80]!r} is not on the allowlist"
    if not allowed:
        return f"{provider.source} {provider.version[:40]!r} is not an allowed version"
    if not allowed & provider.hashes:
        return f"{provider.source} {provider.version} has no allowed hash"
    return None


def check_lock(allowlist: Allowlist, lock_file: str) -> list[LockedProvider]:
    """The lock's providers, all allowed; PROVIDER_NOT_ALLOWED otherwise."""
    try:
        providers = read_lock(lock_file)
    except UnreadableLock as error:
        raise refused(str(error)) from error
    reasons = [r for r in (refusal(allowlist, p) for p in providers) if r]
    if reasons:
        raise refused("; ".join(reasons))
    return providers
