# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""How the assistant's runtimes are launched; all from the environment. Which account they
use is not here: each person connects their own from the web."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PERSONA_DIR = Path(__file__).parents[3] / "assistant_persona"


class AssistantSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SLD_", env_ignore_empty=True)
    """`VAR=` from an env file means unset: the defaults apply."""

    claude_code_bin: str = "claude"
    claude_code_max_turns: int = Field(default=30, ge=1, le=40)
    codex_bin: str = "codex"
    # The three below serve every runtime; the prefix stays from when there was one.
    claude_code_timeout_seconds: float = Field(default=300.0, gt=0)
    claude_code_mcp_url: str = "http://sld-mcp:9009/mcp"
    claude_code_persona_dir: Path = PERSONA_DIR
    """SOUL.md and skills/, the persona every runtime answers with."""


@lru_cache
def assistant_settings() -> AssistantSettings:
    return AssistantSettings()
