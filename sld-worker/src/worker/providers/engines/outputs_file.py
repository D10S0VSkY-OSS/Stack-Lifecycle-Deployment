# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Outputs an engine wrote to a JSON file during apply."""

import json
import os
from pathlib import Path
from typing import Any


def read_outputs(path: Path) -> dict[str, Any]:
    """{} when the file is missing: nothing deployed (plan, destroy, no outputs)."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)  # never follow a planted symlink
    except FileNotFoundError:
        return {}
    with os.fdopen(fd) as handle:
        return json.load(handle)
