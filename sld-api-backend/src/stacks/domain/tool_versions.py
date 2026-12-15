# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The engine version a repository pins, and the release that satisfies a constraint.

A pin is a version file (.terraform-version, .tool-versions ...) in the stack's folder
or above it, or Terraform's required_version. It may be a constraint ("~> 1.6"): the
worker only installs exact versions, so it is resolved against the release list.
"""

import operator
import re
from collections.abc import Callable

# Engine -> (its own version file, its name in asdf/mise .tool-versions)
PIN_FILES = {
    "terraform": (".terraform-version", "terraform"),
    "tofu": (".opentofu-version", "opentofu"),
    "terragrunt": (".terragrunt-version", "terragrunt"),
    "pulumi": (".pulumi-version", "pulumi"),
}
REQUIRED_VERSION = re.compile(r'required_version\s*=\s*"([^"]{1,60})"')
# What a pin may look like to be offered and sent back (the versions route checks it).
PIN_PATTERN = r"^[0-9A-Za-z.,<>=~! -]{0,60}$"
SEMVER = re.compile(r"^v?(\d+(?:\.\d+){0,2})$")


def _tool_versions(text: str, tool: str) -> str:
    for line in text.splitlines():
        parts = line.split("#", 1)[0].split()
        if len(parts) >= 2 and parts[0] == tool:
            return parts[1]
    return ""


def _ancestors(path: str) -> list[str]:
    """path, its parents, then the root ("")."""
    parts = [p for p in path.split("/") if p]
    return ["/".join(parts[:i]) for i in range(len(parts), -1, -1)]


def pinned(engine: str, path: str, read: Callable[[str], str]) -> str:
    """The pin nearest to `path`; read(file path) is "" for a missing file."""
    if engine not in PIN_FILES:
        return ""
    own, tool = PIN_FILES[engine]
    join = lambda folder, name: f"{folder}/{name}" if folder else name  # noqa: E731
    for folder in _ancestors(path):
        found = read(join(folder, own)).strip() or _tool_versions(
            read(join(folder, ".tool-versions")), tool
        )
        if found:
            return found.splitlines()[0].strip()
    return ""


def offered(pin: str) -> str:
    """The pin when the versions route takes it (tfenv's "latest:^1.5" does not)."""
    return pin if re.match(PIN_PATTERN, pin) else ""


def required_version(tf_texts: str) -> str:
    match = REQUIRED_VERSION.search(tf_texts)
    return match.group(1).strip() if match else ""


def _parts(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in version.lstrip("v").split("."))


def _pessimistic(have: tuple, want: tuple) -> bool:
    """~> 1.6 is >= 1.6, < 2.0; ~> 1.6.5 is >= 1.6.5, < 1.7.0."""
    upper = (*want[: max(len(want) - 2, 0)], want[max(len(want) - 2, 0)] + 1)
    return have >= want and have[: len(upper)] < upper


OPERATORS: dict[str, Callable[[tuple, tuple], bool]] = {
    "": operator.eq,
    "=": operator.eq,
    "!=": operator.ne,
    ">": operator.gt,
    ">=": operator.ge,
    "<": operator.lt,
    "<=": operator.le,
    "~>": _pessimistic,
}
CLAUSE = re.compile(r"^\s*(~>|>=|<=|!=|=|>|<)?\s*v?(\d+(?:\.\d+){0,2})\s*$")


def _pad(version: tuple, size: int) -> tuple:
    return version + (0,) * (size - len(version))


def satisfies(version: str, constraint: str) -> bool:
    if not SEMVER.match(version):
        return False
    have = _pad(_parts(version), 3)
    for clause in constraint.split(","):
        match = CLAUSE.match(clause)
        if not match:
            return False
        op, want = match.group(1) or "", _parts(match.group(2))
        if not OPERATORS[op](have, want if op == "~>" else _pad(want, 3)):
            return False
    return True


def resolve(constraint: str, releases: list[str]) -> str:
    """An exact pin as is; otherwise the newest release that satisfies it, else the
    newest release. releases: newest first."""
    exact = SEMVER.match(constraint.strip()) if constraint else None
    if exact and exact.group(1).count(".") == 2:
        return exact.group(1)
    if constraint:
        hit = next((r for r in releases if satisfies(r, constraint)), None)
        if hit:
            return hit
    return releases[0] if releases else ""
