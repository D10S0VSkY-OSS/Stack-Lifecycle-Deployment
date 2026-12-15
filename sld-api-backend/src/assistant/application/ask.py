# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Ask the SLD assistant: start the run, relay events, stop what is cut."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import aclosing
from dataclasses import dataclass, field

import anyio

from src.assistant.domain.connection import ModelNotConnectedError
from src.assistant.domain.model import (
    Asker,
    AssistantEvent,
    Question,
    RunFailed,
    RunFinished,
)
from src.assistant.domain.ports import AssistantGateway

log = logging.getLogger(__name__)
CUT_SHORT = "the assistant stopped answering before finishing"


@dataclass
class LiveRuns:
    """Agent runs in flight by (user, AG-UI run id), so the user can stop their own.

    shortcut: in-process; with several backend replicas a stop may land on another one,
    where the client abort (which also stops) is the fallback. Move to Redis if needed."""

    runs: dict[tuple[int, str], str] = field(default_factory=dict)

    def agent_run(self, user_id: int, run_id: str) -> str | None:
        return self.runs.get((user_id, run_id))


async def ask(
    gateway: AssistantGateway, live: LiveRuns, asker: Asker, question: Question
) -> AsyncIterator[AssistantEvent]:
    """Yields the run's events; a run that ends without a terminal event is reported cut.
    A turn runs on the asker's own connection or not at all."""
    if question.connection is None or question.connection.user_id != asker.user_id:
        raise ModelNotConnectedError
    run_id = await gateway.start(question, asker.session_for(question.thread_id))
    live.runs[(asker.user_id, question.run_id)] = run_id
    ended = False
    try:
        async with aclosing(gateway.events(run_id)) as events:
            async for event in events:
                ended = ended or isinstance(event, RunFinished | RunFailed)
                yield event
        if not ended:
            ended = True
            yield RunFailed(CUT_SHORT)
    finally:
        live.runs.pop((asker.user_id, question.run_id), None)
        if not ended:  # the client went away mid-run: stop the agent too
            with anyio.CancelScope(shield=True):
                await stop_quietly(gateway, run_id)


async def stop(gateway: AssistantGateway, live: LiveRuns, user_id: int, run_id: str) -> None:
    agent_run = live.agent_run(user_id, run_id)
    if agent_run is None:
        raise LookupError("no live run with that id")
    await gateway.stop(agent_run)


async def stop_quietly(gateway: AssistantGateway, run_id: str) -> None:
    try:
        await gateway.stop(run_id)
    except Exception:
        log.warning("could not stop assistant run %s", run_id)
