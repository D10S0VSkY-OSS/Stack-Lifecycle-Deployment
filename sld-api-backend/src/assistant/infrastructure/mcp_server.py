# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""kiboUp Cloudstack AI's MCP server as every runtime names it, and how its results read."""

from typing import Any

Wire = dict[str, Any]
SERVER = "sld"
MCP_PREFIX = f"mcp__{SERVER}__"
NO_TOOLS = "the assistant could not reach kiboUp Cloudstack AI's tools (check sld-mcp and the workspace assistant credential)"


def result_text(content: Any) -> str:
    """MCP results arrive as text parts; the UI tools' part is their JSON."""
    if isinstance(content, list):
        return "\n".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    return str(content or "")
