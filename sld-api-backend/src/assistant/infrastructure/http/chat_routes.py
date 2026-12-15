# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""HTTP edge of the assistant chat: the AG-UI endpoint and stopping one's own run."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from dataclasses import replace
from functools import lru_cache

from ag_ui.core import RunAgentInput
from ag_ui.encoder import EventEncoder
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from redis.asyncio import Redis
from sqlalchemy.orm import Session

from config.api import settings as config
from src.assistant.application.ask import LiveRuns, ask, stop
from src.assistant.domain.connection import ConnectionKind, ModelNotConnectedError
from src.assistant.domain.model import (
    MODEL_NOT_CONNECTED,
    MODEL_UNAVAILABLE,
    AssistantEvent,
    ChatMessage,
    ModelUnavailableError,
    Question,
    RunFailed,
)
from src.assistant.domain.ports import AssistantGateway
from src.assistant.infrastructure.claude_code_cli import ClaudeCodeCli
from src.assistant.infrastructure.cli_gateway import CliGateway
from src.assistant.infrastructure.codex_cli import CodexCli
from src.assistant.infrastructure.gateway_host import check_gateway
from src.assistant.infrastructure.http.agui import AguiTranslator
from src.assistant.infrastructure.identity import asker_of
from src.assistant.infrastructure.mcp_pass import mcp_pass
from src.assistant.infrastructure.settings import assistant_settings
from src.assistant.infrastructure.sql_connections import SqlConnections, open_connections
from src.assistant.infrastructure.turn_lock import RedisTurnLock
from src.shared.security import deps
from src.shared_kernel.domain.locale import browser_locale

log = logging.getLogger(__name__)
router = APIRouter()
CONVERSATION_ROLES = {"user", "assistant"}
NO_PASS = "The assistant has no credential for this workspace"
NOT_CONNECTED = "connect your model in My account to use the assistant"
LOCK_MARGIN = 60.0  # the lock outlives the longest turn by this
_live = LiveRuns()


def live_runs() -> LiveRuns:
    return _live


@lru_cache(maxsize=1)
def gateway() -> AssistantGateway:
    """One process-wide instance: a stop request must find the run another one started."""
    settings = assistant_settings()
    timeout = settings.claude_code_timeout_seconds
    claude = ClaudeCodeCli(
        settings.claude_code_bin,
        settings.claude_code_mcp_url,
        settings.claude_code_max_turns,
        check_gateway,
    )
    redis = Redis(host=config.CACHE_SERVER, port=6379, password=config.CACHE_PASSWD or None)
    codex = CodexCli(
        settings.codex_bin,
        settings.claude_code_mcp_url,
        open_connections,
        RedisTurnLock(redis, timeout + LOCK_MARGIN),
    )
    clis = {
        ConnectionKind.CLAUDE_SUBSCRIPTION: claude,
        ConnectionKind.ANTHROPIC_API: claude,
        ConnectionKind.ANTHROPIC_GATEWAY: claude,
        ConnectionKind.CODEX_SUBSCRIPTION: codex,
        ConnectionKind.OPENAI_API: codex,
    }
    return CliGateway(clis, settings.claude_code_persona_dir, timeout)


def question_of(body: RunAgentInput) -> Question:
    said = [m for m in body.messages if m.role in CONVERSATION_ROLES and isinstance(m.content, str)]
    if not said or said[-1].role != "user":
        raise HTTPException(status_code=422, detail="The last message must be the question")
    history = tuple(ChatMessage(m.role, str(m.content)) for m in said[:-1])
    return Question(str(said[-1].content), history, body.thread_id, body.run_id)


@router.post(
    "/agui",
    response_class=StreamingResponse,
    summary="Ask the assistant (AG-UI SSE)",
    responses={200: {"description": "AG-UI events", "content": {"text/event-stream": {}}}},
)
async def assistant_agui(
    body: RunAgentInput,
    request: Request,
    current_user=Depends(deps.get_current_active_user),
    agent: AssistantGateway = Depends(gateway),
    live: LiveRuns = Depends(live_runs),
    db: Session = Depends(deps.get_db),
) -> StreamingResponse:
    try:
        browser = browser_locale(request.headers.get("accept-language"))
        asker = asker_of(db, current_user)
        question = replace(
            question_of(body),
            mcp=mcp_pass(db, current_user, browser),
            connection=SqlConnections(db).get(asker.user_id),
        )
    finally:
        db.close()  # the stream may last minutes: give the connection back now
    if question.mcp is None:  # no runtime reads with a global key: no pass, no turn
        raise HTTPException(status_code=503, detail=NO_PASS)
    encoder = EventEncoder(accept=request.headers.get("accept") or "text/event-stream")
    translator = AguiTranslator(body.thread_id, body.run_id)

    async def stream() -> AsyncIterator[str]:
        for event in translator.opening():
            yield encoder.encode(event)
        async for found in _guarded(ask(agent, live, asker, question), asker.user_id):
            for event in translator.translate(found):
                yield encoder.encode(event)

    return StreamingResponse(stream(), media_type=encoder.get_content_type())


async def _guarded(events: AsyncIterator[AssistantEvent], user_id: int):
    """The stream has started: a failure is reported in-band, never as a dangling run."""
    try:
        async for event in events:
            yield event
    except ModelNotConnectedError:
        yield RunFailed(NOT_CONNECTED, MODEL_NOT_CONNECTED)
    except ModelUnavailableError as error:
        log.warning("assistant model unavailable user=%s: %s", user_id, error)
        yield RunFailed("the model provider is unavailable", MODEL_UNAVAILABLE)
    except Exception:
        log.exception("assistant run failed user=%s", user_id)
        yield RunFailed("the assistant could not answer")


@router.post("/runs/{run_id}/stop", status_code=204, summary="Stop one of your assistant runs")
async def stop_run(
    run_id: str,
    current_user=Depends(deps.get_current_active_user),
    agent: AssistantGateway = Depends(gateway),
    live: LiveRuns = Depends(live_runs),
) -> Response:
    try:
        await stop(agent, live, int(current_user.id), run_id)
    except LookupError:
        raise HTTPException(status_code=404, detail="No live run with that id") from None
    return Response(status_code=204)
