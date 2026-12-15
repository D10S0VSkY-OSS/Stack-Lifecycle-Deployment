# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A `.terraform.lock.hcl` read with a real HCL parser, strictly.

The lock comes from the tenant's plan step, so a regex could be made to miss a block
(one hidden in a string, a nested block, odd spacing). Here the whole file must parse,
hold only `provider "…" { version, constraints, hashes }` blocks, and stay small;
anything else is refused, never skipped.
"""

from dataclasses import dataclass

import hcl2

MAX_LOCK_BYTES = 256 * 1024
_ATTRIBUTES = frozenset({"version", "constraints", "hashes"})


class UnreadableLock(ValueError):
    """The lock is not one terraform writes: refuse the deploy."""


@dataclass(frozen=True)
class LockedProvider:
    source: str
    version: str
    hashes: frozenset[str]


def read_lock(text: str) -> list[LockedProvider]:
    if len(text.encode()) > MAX_LOCK_BYTES:
        raise UnreadableLock("the lock file is too large")
    if not text.strip():
        return []
    try:
        tree = hcl2.loads(text.replace("\r\n", "\n"))
    except Exception as error:  # any parser failure is a refusal
        raise UnreadableLock("the lock file does not parse") from error
    if set(tree) - {"provider"}:
        raise UnreadableLock("the lock file holds more than provider blocks")
    return [_provider(block) for block in tree.get("provider", [])]


def _provider(block) -> LockedProvider:
    if not (isinstance(block, dict) and len(block) == 1):
        raise UnreadableLock("a provider block without one label")
    [(source, body)] = block.items()
    if not (isinstance(body, dict) and set(body) <= _ATTRIBUTES):
        raise UnreadableLock(f"provider {str(source)[:80]!r} has unexpected content")
    version, hashes = body.get("version", ""), body.get("hashes", [])
    if not (isinstance(version, str) and isinstance(hashes, list)):
        raise UnreadableLock(f"provider {str(source)[:80]!r} is malformed")
    if not all(isinstance(h, str) for h in hashes):
        raise UnreadableLock(f"provider {str(source)[:80]!r} has a malformed hash")
    return LockedProvider(str(source), version, frozenset(hashes))
