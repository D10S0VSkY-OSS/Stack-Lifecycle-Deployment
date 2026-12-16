# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What an incoming call says: its id, its branch and the variables it may set."""

import json

# The sender's own id of the call: a second one with the same id does nothing.
CALL_IDS = ("idempotency-key", "x-github-delivery", "x-gitlab-event-uuid")
MAX_VALUE = 1000


def call_id(headers) -> str | None:
    found = next((headers[name] for name in CALL_IDS if headers.get(name)), None)
    return found[:200] if found else None


def parsed(body: bytes) -> dict:
    try:
        found = json.loads(body) if body else {}
    except ValueError, RecursionError:
        return {}
    return found if isinstance(found, dict) else {}


def ignored_because(headers, payload: dict, branch: str | None) -> str | None:
    if headers.get("x-github-event") == "ping":
        return "PING"
    if branch and payload.get("ref") not in (branch, f"refs/heads/{branch}"):
        return "OTHER_BRANCH"
    return None


def variables_of(payload: dict, allowed: list[str]) -> dict:
    """Only names the trigger lists, and only plain values."""
    sent = payload.get("variables")
    if not isinstance(sent, dict):
        return {}
    return {
        name: sent[name]
        for name in allowed
        if isinstance(sent.get(name), str | int | float | bool)
        and len(str(sent[name])) <= MAX_VALUE
    }
