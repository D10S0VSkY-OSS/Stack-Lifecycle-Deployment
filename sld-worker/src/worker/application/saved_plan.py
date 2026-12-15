# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The saved plan a gated container deploy carries from its plan step to its apply step.

The dispatcher hashes the plan file it received (never a hash the job reports) and
the plan JSON it judged. The apply step writes the file, re-hashes it right before
apply and re-derives the JSON from it: any mismatch refuses the apply.
"""

import base64
import binascii
import hashlib
import json
from dataclasses import dataclass, replace
from pathlib import Path

from src.worker.application.policy_gate import PolicyRefused
from src.worker.security.workspace_files import write_inside

MAX_PLAN_BYTES = 8 * 1024 * 1024
MAX_LOCK_BYTES = 256 * 1024
LOCK_FILE = ".terraform.lock.hcl"
UNREADABLE = "POLICY_UNAVAILABLE: the plan step returned no readable plan"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_digest(plan: dict | None) -> str:
    return digest(json.dumps(plan, sort_keys=True, separators=(",", ":")).encode())


@dataclass(frozen=True)
class SavedPlan:
    content: bytes
    sha256: str
    plan_digest: str  # of the plan JSON the dispatcher judged
    lock_file: str = ""

    def to_document(self) -> dict:
        return {
            "content": base64.b64encode(self.content).decode(),
            "sha256": self.sha256,
            "plan_digest": self.plan_digest,
            "lock_file": self.lock_file,
        }

    @classmethod
    def from_document(cls, document: dict) -> SavedPlan:
        content = base64.b64decode(document["content"], validate=True)
        return cls(content, document["sha256"], document["plan_digest"], document["lock_file"])

    def write(self, root: Path, plan_path: Path, lock_path: Path) -> None:
        write_inside(root, plan_path, self.content)
        if self.lock_file:  # the plan embeds its locks; init must pick the same providers
            write_inside(root, lock_path, self.lock_file)

    def judged(self, plan: dict | None) -> SavedPlan:
        return replace(self, plan_digest=json_digest(plan))

    def check_file(self, plan_path: Path) -> None:
        if digest(plan_path.read_bytes()) != self.sha256:
            raise PolicyRefused("PLAN_TAMPERED: the plan file differs from the judged one")

    def check(self, plan_path: Path, derived_plan: dict | None) -> None:
        """Right before apply: the file on disk and its JSON are what was judged."""
        self.check_file(plan_path)
        if json_digest(derived_plan) != self.plan_digest:
            raise PolicyRefused("PLAN_TAMPERED: the plan JSON differs from the judged one")

    def applied(self, plan_path: Path, derived_plan: dict | None) -> dict:
        """What the apply step saw on disk, for the dispatcher to compare."""
        return {"sha256": digest(plan_path.read_bytes()), "plan_digest": json_digest(derived_plan)}

    def confirm_applied(self, result: object) -> None:
        """Dispatcher side: the apply step must report the judged file and JSON. It runs
        after apply (a job could still lie), so a mismatch marks the deploy tampered."""
        seen = result.get("applied_plan") if isinstance(result, dict) else None
        expected = {"sha256": self.sha256, "plan_digest": self.plan_digest}
        if seen != expected:
            raise PolicyRefused("PLAN_TAMPERED: the applied plan is not the judged one")


def _decoded(staged: dict) -> tuple[bytes, str]:
    lock = staged.get("lock_file") or ""
    if not isinstance(lock, str):
        raise ValueError("lock file of the wrong type")
    return base64.b64decode(staged["plan_file"], validate=True), lock


def received(staged: object) -> SavedPlan:
    """The plan step's file, checked and hashed by the dispatcher; PolicyRefused if not.
    Its JSON is not taken from that job: a credential-less step derives it."""
    try:
        content, lock = _decoded(staged)  # type: ignore[arg-type]
    except (KeyError, TypeError, ValueError, AttributeError, binascii.Error) as error:
        raise PolicyRefused(UNREADABLE) from error
    if len(content) > MAX_PLAN_BYTES or len(lock) > MAX_LOCK_BYTES:
        raise PolicyRefused("POLICY_UNAVAILABLE: the saved plan is over the size limit")
    return SavedPlan(content, digest(content), "", lock)


def shown(result: object) -> dict | None:
    """The plan JSON the credential-less step derived; PolicyRefused when unreadable."""
    plan = result.get("plan", False) if isinstance(result, dict) else False
    if plan is not None and not isinstance(plan, dict):
        raise PolicyRefused("POLICY_UNAVAILABLE: the plan could not be read back")
    return plan
