# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Unvetted Rego never reaches the serving OPA: it is checked and drafts are tried
by a pinned `opa` binary in a subprocess (SLD_OPA_BIN, `opa` on PATH by default),
with a capabilities file without network, IO or OPA builtins, `trace` and `print`,
a timeout, an empty environment, memory, CPU and file limits, and, where the kernel
lets an unprivileged process have one, a network namespace of its own (no network).
Rego and inputs are capped before the binary sees them."""

import json
import os
import resource
import shutil
import subprocess
import tempfile
from functools import cached_property
from pathlib import Path

from src.opa_policies.domain.verdict import PolicyUnavailableError
from src.shared_kernel.domain.errors import ValidationFailedError

REFUSED_NAMESPACES = ("http", "net", "io", "opa")
REFUSED_BUILTINS = ("trace", "print")
TIMEOUT = 5
MAX_REGO = 256 * 1024
MAX_INPUT = 1024 * 1024
LIMITS = {
    resource.RLIMIT_AS: 2 * 1024**3,  # Go reserves address space up front
    resource.RLIMIT_CPU: TIMEOUT + 1,
    resource.RLIMIT_NOFILE: 64,
}


def confine() -> None:
    """In the child, before exec: limits, then no network where the kernel allows."""
    for limit, value in LIMITS.items():
        resource.setrlimit(limit, (value, value))
    try:
        os.unshare(os.CLONE_NEWUSER | os.CLONE_NEWNET)
    except OSError:  # shortcut: seccomp/userns off (Docker default); capabilities still bar http
        pass


def _capped(text: str, limit: int, code: str) -> str:
    if len(text.encode()) > limit:
        raise ValidationFailedError(f"over {limit // 1024} KB", code=code)
    return text


def _refused(name: str) -> bool:
    return name.split(".")[0] in REFUSED_NAMESPACES or name in REFUSED_BUILTINS


class OpaCli:
    def __init__(self, binary: str):
        self.binary = binary

    def _run(self, args: list[str], stdin: str = "") -> subprocess.CompletedProcess:
        try:
            return subprocess.run(
                [self.binary, *args],
                input=stdin,
                capture_output=True,
                text=True,
                timeout=TIMEOUT,
                env={},
                preexec_fn=confine,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise PolicyUnavailableError("the policy checker did not answer") from error

    @cached_property
    def capabilities(self) -> str:
        found = json.loads(self._run(["capabilities", "--current"]).stdout)
        found["builtins"] = [b for b in found["builtins"] if not _refused(b["name"])]
        path = Path(tempfile.mkdtemp(prefix="sld-opa-")) / "capabilities.json"
        path.write_text(json.dumps(found))
        return str(path)

    def _with_module(self, rego: str, args: list[str], stdin: str = ""):
        with tempfile.TemporaryDirectory(prefix="sld-rego-") as folder:
            module = Path(folder) / "policy.rego"
            module.write_text(_capped(rego, MAX_REGO, "REGO_TOO_LARGE"))
            return self._run([*args, str(module)], stdin)

    def ast_of(self, rego: str) -> dict:
        """The parsed AST after a compile with the restricted capabilities, or 422."""
        checked = self._with_module(
            rego, ["check", "--capabilities", self.capabilities, "--format", "json"]
        )
        if checked.returncode != 0:
            errors = json.loads(checked.stdout or checked.stderr or "{}").get("errors") or []
            lines = (
                f"line {e.get('location', {}).get('row', '?')}: {e.get('message')}" for e in errors
            )
            raise ValidationFailedError(
                "; ".join(lines) or "the policy does not compile", code="REGO_INVALID"
            )
        return json.loads(self._with_module(rego, ["parse", "--format", "json"]).stdout)

    def evaluate(self, rego: str, query: str, document: dict) -> object:
        args = [
            "eval",
            "--capabilities",
            self.capabilities,
            "-I",
            "--format",
            "json",
            f"data.{query}",
            "-d",
        ]
        stdin = _capped(json.dumps(document), MAX_INPUT, "INPUT_TOO_LARGE")
        answer = self._with_module(rego, args, stdin)
        if answer.returncode != 0:
            raise ValidationFailedError("the policy failed on this input", code="REGO_EVAL_FAILED")
        found = json.loads(answer.stdout).get("result") or [{}]
        return (found[0].get("expressions") or [{}])[0].get("value")


def cli_from_env() -> OpaCli | None:
    binary = os.getenv("SLD_OPA_BIN") or shutil.which("opa")
    return OpaCli(binary) if binary else None
