# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Which engine a folder of a repository is for."""


def detect_iac_type(dir_path: str, filenames: set[str]) -> str | None:
    """Classify a directory as a stack by the IaC files it directly contains.
    Returns the iac_type ('terragrunt'/'tofu'/'terraform') or None if not a stack.
    OpenTofu and Terraform both use .tf files, so tofu is inferred from the path
    (an 'opentofu'/'tofu' path segment)."""
    if "terragrunt.hcl" in filenames:
        return "terragrunt"
    if any(f.endswith(".tf") for f in filenames):
        segments = {s.lower() for s in dir_path.split("/") if s}
        return "tofu" if segments & {"opentofu", "tofu"} else "terraform"
    return None
