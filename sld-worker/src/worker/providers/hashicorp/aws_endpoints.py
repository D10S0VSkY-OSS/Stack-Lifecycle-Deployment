# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Point every `aws` provider of a terraform or tofu run at an operator-allowed
endpoint (LocalStack) through an override file.

The hashicorp/aws provider honours AWS_ENDPOINT_URL only from 5.x on: a stack pinned
to 4.x would send LocalStack's test keys to real AWS. When the run's credentials
carry an endpoint the operator allowlists (security/aws_endpoint.py), this file sets
it per service; a tenant's endpoint alone writes nothing.

Override merging (checked on terraform 1.17 and tofu 1.13): a `provider "aws"`
override reaches the default configuration only, an aliased one must override an
alias the root module declares, and its `endpoints` block replaces the repository's.
So one block per configuration the root module declares, each with every endpoint.
"""

import json
import logging
import os
import re
from pathlib import Path
from typing import Any

import hcl2

from src.worker.domain.interfaces.engine import Workspace
from src.worker.security.aws_endpoint import allowed_origin
from src.worker.security.workspace_files import write_inside

log = logging.getLogger(__name__)
ENDPOINTS_FILE = "sld_aws_endpoints_override.tf"
# shortcut: keys valid on aws 4.67, 5.100 and 6.75 (aws < 4.0 lacks s3_use_path_style);
# a service missing here still goes to AWS, so add it when a stack needs it.
SERVICES = (
    "acm", "apigateway", "autoscaling", "cloudformation", "cloudwatch", "dynamodb",
    "ec2", "ecr", "elb", "elbv2", "events", "firehose", "iam", "kinesis", "kms",
    "lambda", "logs", "opensearch", "rds", "redshift", "route53", "s3", "s3control",
    "secretsmanager", "ses", "sfn", "sns", "sqs", "ssm", "sts",
)  # fmt: skip
ALIAS = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")  # rendered into HCL: identifiers only
_NOFOLLOW = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK


class AwsProvidersUnreadable(ValueError):
    """The root module could not be read for aws aliases: the run stops (fail-closed)."""


# Config files each CLI loads; tofu also reads .tofu, which shadows the same-stem .tf.
SUFFIXES = {
    "terraform": (".tf", ".tf.json"),
    "tofu": (".tf", ".tf.json", ".tofu", ".tofu.json"),
}
_SHADOWED_BY = {".tf": ".tofu", ".tf.json": ".tofu.json"}


def _split(name: str, suffixes: tuple[str, ...]) -> tuple[str, str] | None:
    suffix = next((s for s in sorted(suffixes, key=len, reverse=True) if name.endswith(s)), "")
    return (name.removesuffix(suffix), suffix) if suffix else None


def _is_override(stem: str) -> bool:
    return stem == "override" or stem.endswith("_override")


def _primary_files(names: set[str], suffixes: tuple[str, ...]) -> list[str]:
    """Non-override config files, minus a .tf that a loaded .tofu of the same stem shadows."""
    split = {name: part for name in names if (part := _split(name, suffixes))}
    loaded = set(split.values())
    return sorted(
        name
        for name, (stem, suffix) in split.items()
        if not _is_override(stem) and (stem, _SHADOWED_BY.get(suffix)) not in loaded
    )


def _parsed(path: Path) -> dict[str, Any]:
    try:  # never through a planted symlink; the parser's text may echo the file
        with os.fdopen(os.open(path, _NOFOLLOW), encoding="utf-8") as handle:
            return json.load(handle) if path.name.endswith(".json") else hcl2.load(handle)
    except Exception as err:
        raise AwsProvidersUnreadable(f"{path.name}: cannot read its provider blocks") from err


def _as_list(value: Any) -> list:
    return value if isinstance(value, list) else [value]


def _aliases_in(document: dict[str, Any]) -> list[str]:
    entries = [e for e in _as_list(document.get("provider") or []) if isinstance(e, dict)]
    bodies = [b for e in entries for b in _as_list(e.get("aws") or [])]
    return [b["alias"] for b in bodies if isinstance(b, dict) and "alias" in b]


def aws_aliases(directory: Path, suffixes: tuple[str, ...] = SUFFIXES["terraform"]) -> list[str]:
    """Aliases of `aws` in the root module's primary files (sorted, unique)."""
    names = _primary_files({entry.name for entry in os.scandir(directory)}, suffixes)
    found = {alias for name in names for alias in _aliases_in(_parsed(directory / name))}
    bad = [alias for alias in found if not isinstance(alias, str) or not ALIAS.match(alias)]
    if bad:
        raise AwsProvidersUnreadable("an aws provider alias is not a plain identifier")
    return sorted(found)


def _block(origin: str, alias: str | None) -> str:
    endpoints = "".join(f'    {service} = "{origin}"\n' for service in SERVICES)
    head = f'  alias = "{alias}"\n' if alias else ""
    return (
        'provider "aws" {\n' + head
        + "  skip_credentials_validation = true\n"
        + "  skip_requesting_account_id  = true\n"
        + "  skip_metadata_api_check     = true\n"
        + "  s3_use_path_style           = true\n"
        + "  endpoints {\n" + endpoints + "  }\n}\n"
    )  # fmt: skip


def endpoints_override(origin: str, aliases: list[str]) -> str:
    return "\n".join(_block(origin, alias) for alias in [None, *aliases])


def checked_origin(credentials: dict[str, str]) -> str | None:
    """The credentials' endpoint when the operator allows it; None (logged) otherwise."""
    url = credentials.get("AWS_ENDPOINT_URL")
    origin = allowed_origin(url)
    if origin is None and url:
        log.warning("AWS endpoint not in the operator allowlist: no endpoint override")
    return origin


def write_override(directory: Path, root: Path, origin: str, tool: str) -> None:
    """The override for the module in `directory` (inside `root`); KeyError: unknown tool."""
    override = endpoints_override(origin, aws_aliases(directory, SUFFIXES[tool]))
    write_inside(root, directory / ENDPOINTS_FILE, override)


def write_endpoints(workspace: Workspace, credentials: dict[str, str], tool: str) -> None:
    """The override when the credentials' endpoint is operator-allowed; else nothing."""
    origin = checked_origin(credentials)
    if origin is not None:
        write_override(workspace.path, workspace.run_root, origin, tool)
