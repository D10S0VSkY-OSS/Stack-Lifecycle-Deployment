# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The files of each template, shipped inside the API's image."""

from pathlib import Path

ROOT = Path(__file__).parent / "templates"


def files_of(template: str) -> dict[str, str]:
    """path in the new repository -> text: the shared files and the template's own."""
    return {
        path.relative_to(folder).as_posix(): path.read_text(encoding="utf-8")
        for folder in (ROOT / "shared", ROOT / template)
        for path in sorted(folder.rglob("*"))
        if path.is_file() and not {"__pycache__", "node_modules", ".venv"} & set(path.parts)
    }
