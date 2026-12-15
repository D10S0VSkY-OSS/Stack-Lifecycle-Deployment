# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The retired v1 role names live only in the alias table and the migration's tests."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RETIRED = r"darth_vader|stormtrooper|R2-D2|yoda|grogu"
ALLOWED = {
    "sld-api-backend/src/identity/domain/legacy_roles.py",
    "sld-api-backend/test_unit/test_retired_role_names.py",
    "sld-api-backend/test_unit/test_role_key_safety.py",
    "sld-api-backend/test_unit/test_role_rename.py",
    "sld-api-backend/test_unit/test_squad_migration.py",
}


def test_no_retired_role_name_outside_the_allowlist():
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("needs the git checkout")
    found = subprocess.run(
        ["git", "grep", "-l", "-i", "-E", RETIRED, "--", "."],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert found.returncode in (0, 1), found.stderr
    assert set(found.stdout.split()) - ALLOWED == set()
