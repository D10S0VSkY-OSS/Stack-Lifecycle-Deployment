# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The kiboUp Cloudstack AI persona every runtime answers with: SOUL.md, then each skill's body
(frontmatter dropped) under a `# Skill:` header."""

from __future__ import annotations

from pathlib import Path

from src.assistant.domain.model import ModelUnavailableError

FRONTMATTER = "---\n"
CHAT_HINT = (
    "You're answering inside kiboUp Cloudstack AI's web chat, which renders Markdown: headings, "
    "bold, lists, tables and links. Use tables to compare deployments or stacks."
)
MISSING = "the kiboUp Cloudstack AI persona (assistant_persona/SOUL.md) is missing"


def persona(root: Path) -> str:
    """Fail closed: without the persona the CLI would answer as a generic assistant."""
    soul = root / "SOUL.md"
    if not soul.is_file():
        raise ModelUnavailableError(MISSING)
    skills = [_skill(path) for path in sorted(root.glob("skills/*/SKILL.md"))]
    return "".join([soul.read_text(), *skills, "\n\n", CHAT_HINT, "\n"])


def _skill(path: Path) -> str:
    return f"\n\n---\n\n# Skill: {path.parent.name}\n\n{_body(path.read_text())}"


def _body(text: str) -> str:
    if not text.startswith(FRONTMATTER):
        return text
    _, separator, body = text[len(FRONTMATTER) :].partition("\n" + FRONTMATTER)
    return body if separator else text
