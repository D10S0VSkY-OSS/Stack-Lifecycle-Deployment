# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The assistant's gateway: each turn is one run of a vendor's CLI, on the connection of
the person who asks.

What differs per vendor (arguments, environment, files, output) is an `AgentCli`. Shared
here: an empty private directory per turn, an environment with nothing of the API's own
(no database, vault or cloud secrets), one process group, the deadline and the stop."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import signal
import tempfile
from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping
from contextlib import AbstractAsyncContextManager, aclosing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import anyio

from src.assistant.domain.connection import ConnectionKind, ModelNotConnectedError
from src.assistant.domain.model import (
    AssistantEvent,
    ModelUnavailableError,
    Question,
    RunFailed,
    RunFinished,
    new_id,
)
from src.assistant.infrastructure.mcp_server import Wire
from src.assistant.infrastructure.persona import persona
from src.assistant.infrastructure.turn_input import prompt, workspace_note

LINE_LIMIT = 16 * 1024 * 1024  # tool results arrive as one JSON line each
TIMED_OUT = "the model cli timed out"
EXITED = "the model cli exited with code {code}"
NOT_STARTED = "the model cli could not start"
STOPPED = "the run was stopped"
Process = asyncio.subprocess.Process
Translate = Callable[[Wire], list[AssistantEvent]]


@dataclass(frozen=True)
class Launch:
    argv: list[str]
    env: dict[str, str] = field(repr=False)


class AgentCli(Protocol):
    def turn(
        self, root: Path, question: Question, system: str
    ) -> AbstractAsyncContextManager[Launch]:
        """Writes the turn's files under `root` and answers how to start the CLI; on exit
        (the process is gone by then) it takes back what the CLI left there."""
        ...

    def translator(self) -> Translate:
        """A fresh reader of one run's output lines."""
        ...


@dataclass
class Run:
    question: Question
    process: Process | None = None
    stopped: bool = False

    def stop(self) -> None:
        self.stopped = True
        if self.process is not None:
            kill_group(self.process)


class CliGateway:
    """Shared by every request of the process, so a stop finds its run."""

    def __init__(
        self, clis: Mapping[ConnectionKind, AgentCli], persona_dir: Path, timeout_seconds: float
    ) -> None:
        self._clis = clis
        self._persona_dir = persona_dir
        self._timeout = timeout_seconds
        self._runs: dict[str, Run] = {}

    async def start(self, question: Question, session_id: str) -> str:
        """No agent session: earlier turns travel in the prompt (`session_id` unused)."""
        run_id = new_id()
        self._runs[run_id] = Run(question)
        return run_id

    async def stop(self, run_id: str) -> None:
        if run := self._runs.get(run_id):
            run.stop()

    async def events(self, run_id: str) -> AsyncGenerator[AssistantEvent]:
        run = self._runs[run_id]
        try:
            async with aclosing(self._turn(run)) as events:
                async for event in events:
                    yield event
        except ModelUnavailableError:
            if not run.stopped:
                raise
            yield RunFailed(STOPPED)
        finally:
            del self._runs[run_id]

    async def _turn(self, run: Run) -> AsyncGenerator[AssistantEvent]:
        if run.question.connection is None:
            raise ModelNotConnectedError
        cli = self._clis[run.question.connection.kind]
        system = persona(self._persona_dir) + workspace_note(run.question)
        with tempfile.TemporaryDirectory(prefix="sld-assistant-") as name:
            root = Path(name)
            async with cli.turn(root, run.question, system) as launch:
                if run.stopped:  # while it waited for its turn
                    raise ModelUnavailableError(STOPPED)
                run.process = process = await _spawn(launch, root)
                if run.stopped:  # while it was being started
                    kill_group(process)
                try:
                    await _send(process, prompt(run.question))
                    async for event in self._read(process, cli.translator()):
                        yield event
                finally:
                    kill_group(process)
                    with anyio.CancelScope(shield=True):
                        await process.wait()

    async def _read(self, process: Process, translate: Translate) -> AsyncGenerator[AssistantEvent]:
        """The deadline covers only waits on the CLI, never the consumer holding an event."""
        assert process.stdout is not None
        deadline = asyncio.get_running_loop().time() + self._timeout
        while raw := await _before(deadline, process.stdout.readline()):
            for event in translate(_line(raw)):
                yield event
                if isinstance(event, RunFinished | RunFailed):
                    return
        code = await _before(deadline, process.wait())
        if code != 0:
            raise ModelUnavailableError(EXITED.format(code=code))


async def _spawn(launch: Launch, root: Path) -> Process:
    home, cwd = root / "home", root / "cwd"
    home.mkdir()
    cwd.mkdir()
    try:
        return await asyncio.create_subprocess_exec(
            *launch.argv,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            cwd=cwd,
            # TMPDIR: the CLIs' own scratch files go away with the turn too.
            env={"PATH": os.environ.get("PATH", ""), "HOME": str(home), "TMPDIR": str(root)}
            | launch.env,
            start_new_session=True,  # its own process group, killed as a whole
            limit=LINE_LIMIT,
        )
    except OSError as error:
        raise ModelUnavailableError(NOT_STARTED) from error


async def _send(process: Process, text: str) -> None:
    assert process.stdin is not None
    with contextlib.suppress(ConnectionError):  # an early exit shows up when reading
        process.stdin.write(text.encode())
        await process.stdin.drain()
        process.stdin.close()


async def _before[T](deadline: float, waiting: Awaitable[T]) -> T:
    try:
        async with asyncio.timeout_at(deadline):
            return await waiting
    except TimeoutError as error:
        raise ModelUnavailableError(TIMED_OUT) from error


def kill_group(process: Process) -> None:
    if process.returncode is None:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)


def write_private(path: Path, text: str) -> Path:
    """Credentials on disk: owner only, removed with the turn's directory."""
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as file:
        file.write(text)
    return path


def _line(raw: bytes) -> Wire:
    try:
        found = json.loads(raw)
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}
