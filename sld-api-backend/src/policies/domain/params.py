# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A policy's parameters and a run's summary are stored as JSON text."""

import json


def decode_params(value) -> dict:
    """Decode the JSON-encoded params column into a dict (never mutates the ORM
    row — mutating the tracked attribute would try to persist a dict to VARCHAR)."""
    if isinstance(value, dict):
        return value
    try:
        return json.loads(value) if value else {}
    except Exception:
        return {}
