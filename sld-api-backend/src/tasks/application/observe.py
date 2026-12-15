# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A task's state from the queue, and what its finish teaches the deployment.

The worker has no database: polling a finished task is where the API persists the
plan's cost, the drift result and a gate refusal, and emits the "finished" event.
The caller has checked the task is the caller's to read.
"""

import ast
from typing import Protocol


class TaskDesk(Protocol):
    """The queue's results and the deployment a task ran for."""

    def result(self, task_id: str): ...

    def save_cost(self, task_id: str, cost: dict) -> None: ...

    def save_drift(self, task_id: str, drift: bool) -> None: ...

    def learn_power(self, task_id: str, result, command: str | None) -> None:
        """A finished power job's saved capacities and status; a finished apply or
        destroy (command) makes the power status stale. Best effort."""

    def save_gate_refusal(self, task_id: str, result) -> None: ...

    def announce_finish(self, task_id: str, state: str) -> None:
        """The lifecycle "finished" event, once per task and state. Best effort."""


def observe_task(desk: TaskDesk, task_id: str) -> dict:
    a = desk.result(task_id)
    cstr = str(a.info)
    try:
        parse = ast.literal_eval(cstr)
    except Exception:
        parse = str(cstr)
    _learn(desk, task_id, a, parse)
    if a.state in ("SUCCESS", "FAILURE"):
        desk.announce_finish(task_id, a.state)
    return {"result": {"state": a.state, "module": parse, "status": a.status}}


def _learn(desk: TaskDesk, task_id: str, a, parse) -> None:
    told = parse if a.state == "SUCCESS" and isinstance(parse, dict) else {}
    # When a plan finishes, its result carries the estimated cost — persist it
    # onto the deployment (best-effort) so the UI/FinOps can show it. This is the
    # only place the API sees the (DB-free) worker's result, and the UI polls it.
    if isinstance(told.get("cost"), dict):
        desk.save_cost(task_id, told["cost"])
    # A finished drift check carries a boolean "drift" — persist it (and the time)
    # onto the deployment so the list can show an in-sync / drift badge.
    if isinstance(told.get("drift"), bool):
        desk.save_drift(task_id, told["drift"])
    command = told.get("command")
    desk.learn_power(task_id, a, command if command in ("apply", "destroy") else None)
    # A deploy the plan gate refused: keep its reasons on the deployment.
    if a.state == "FAILURE":
        desk.save_gate_refusal(task_id, a)
