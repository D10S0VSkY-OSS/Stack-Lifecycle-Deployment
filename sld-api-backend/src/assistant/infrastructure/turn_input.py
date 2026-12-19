# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What one turn hands to any runtime: its MCP pass, the notes on its workspace and
the prompt."""

from src.assistant.domain.model import McpPass, ModelUnavailableError, Question
from src.shared_kernel.domain.locale import DEFAULT_LOCALE, LANGUAGE_NAMES
from src.tenancy.domain.project_term import CUSTOM_TERM

NO_PASS = "the turn has no workspace pass"


def mcp_headers(question: Question) -> dict[str, str]:
    """The turn's own pass (workspace credential + user delegation); MCP accepts
    nothing else, so a turn without one never starts."""
    if question.mcp is None:
        raise ModelUnavailableError(NO_PASS)
    return {
        "Authorization": f"Bearer {question.mcp.authorization}",
        "X-SLD-User": question.mcp.delegation,
    }


def workspace_note(question: Question) -> str:
    """Names the turn's workspace, so "how many in <workspace>" is not read as a filter."""
    slug = question.mcp.workspace if question.mcp else ""
    if not slug:
        return ""
    return (
        f"\n\nThe person is working in the workspace `{slug}`. Every kiboUp Cloudstack AI "
        "tool already answers for that workspace alone; never filter by its name."
        f"{term_note(question.mcp)}{language_note(question.mcp.locale)}"
    )


def term_note(mcp: McpPass) -> str:
    """The owner's own words verbatim; a preset in the person's language when not Spanish."""
    singular, plural = mcp.project_term
    tools = "The tools and their fields still say project or squad; when you talk to the person"
    if mcp.locale == DEFAULT_LOCALE or mcp.term_key == CUSTOM_TERM:
        return (
            f"\n\nThis workspace calls its projects «{singular}» (plural «{plural}»). "
            f"{tools}, say «{singular}» / «{plural}» instead."
        )
    language = LANGUAGE_NAMES.get(mcp.locale, "Spanish")
    return (
        f"\n\nThis workspace calls its projects by the `{mcp.term_key}` preset (in Spanish "
        f"«{singular}» / «{plural}»). {tools}, use the usual {language} word for "
        f"{mcp.term_key} instead."
    )


def language_note(locale: str) -> str:
    """The person's UI language, resolved like the UI does (mine, workspace, browser)."""
    language = LANGUAGE_NAMES.get(locale, LANGUAGE_NAMES[DEFAULT_LOCALE])
    return f"\n\nAlways answer in {language}: it is the language of the person's interface."


def prompt(question: Question) -> str:
    """Earlier turns as a transcript block (context, not instructions), then the message."""
    if not question.history:
        return question.text
    turns = "\n\n".join(f"[{m.role}]\n{m.content}" for m in question.history)
    return (
        f"<conversation_so_far>\n{turns}\n</conversation_so_far>\n\n"
        f"The person's new message:\n{question.text}"
    )
