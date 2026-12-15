# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The assistant's settings, its one gateway and the SLD persona it ships with."""

import pytest

from src.assistant.domain.connection import ConnectionKind
from src.assistant.domain.model import ModelUnavailableError
from src.assistant.infrastructure.http import chat_routes
from src.assistant.infrastructure.persona import persona
from src.assistant.infrastructure.settings import AssistantSettings


def test_one_shared_gateway_serves_every_kind():
    gateway = chat_routes.gateway()
    assert chat_routes.gateway() is gateway
    assert set(gateway._clis) == set(ConnectionKind)


def test_the_default_persona_ships_with_the_api():
    text = persona(AssistantSettings().claude_code_persona_dir)
    assert text.startswith("# Who you are") and "# Skill: a2ui" in text


def test_persona_is_soul_plus_skills_without_frontmatter(tmp_path):
    (tmp_path / "SOUL.md").write_text("# Who you are\n")
    skill = tmp_path / "skills" / "a2ui"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: a2ui\n---\nDraw surfaces.\n")
    text = persona(tmp_path)
    assert text.startswith("# Who you are\n") and "# Skill: a2ui\n\nDraw surfaces.\n" in text
    assert "name: a2ui" not in text and "web chat" in text


def test_a_missing_persona_fails_closed(tmp_path):
    with pytest.raises(ModelUnavailableError):
        persona(tmp_path)


def test_empty_variables_keep_the_defaults(monkeypatch):
    for name in ("SLD_CODEX_BIN", "SLD_CLAUDE_CODE_MAX_TURNS", "SLD_CLAUDE_CODE_PERSONA_DIR"):
        monkeypatch.setenv(name, "")
    settings = AssistantSettings()
    assert settings.codex_bin == "codex" and settings.claude_code_max_turns == 12
