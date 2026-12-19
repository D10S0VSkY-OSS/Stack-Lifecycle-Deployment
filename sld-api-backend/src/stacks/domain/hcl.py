# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Values written as Terraform literals: text can never open an expression."""

import json
import re
from typing import Any

from src.shared_kernel.domain.errors import ValidationFailedError

CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")

# An empty project_id is the connected account's own project, as in any other stack.
ACCOUNT_PROJECT = """data "google_client_config" "account" {}

locals {
  project_id = var.project_id != "" ? var.project_id : data.google_client_config.account.project
}
"""


class BadComposition(ValidationFailedError):
    code = "BAD_COMPOSITION"


def text(value: str) -> str:
    """A quoted HCL string; ${ and %{ stay text."""
    if CONTROL.search(value):
        raise BadComposition("texts cannot hold control characters")
    return json.dumps(value, ensure_ascii=False).replace("${", "$${").replace("%{", "%%{")


def literal(value: Any, indent: int = 2) -> str:
    pad, end = " " * (indent + 2), " " * indent
    if isinstance(value, dict):
        if "$ref" in value:
            return value["$ref"]
        if not value:
            return "{}"
        rows = [
            f"{pad}{k if KEY.match(k) else text(k)} = {literal(v, indent + 2)}"
            for k, v in value.items()
        ]
        return "{\n" + "\n".join(rows) + f"\n{end}}}"
    if isinstance(value, list):
        if not value:
            return "[]"
        return "[\n" + "".join(f"{pad}{literal(v, indent + 2)},\n" for v in value) + f"{end}]"
    if isinstance(value, str):
        return text(value)
    return json.dumps(value)  # number, true, false, null


def block(head: str, rows: list[tuple[str, str]]) -> str:
    return f"{head} {{\n" + "".join(f"  {k} = {v}\n" for k, v in rows) + "}\n"
