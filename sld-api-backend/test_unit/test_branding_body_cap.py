# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The logo upload's body cap answers 413 before the body is read whole."""

import asyncio

from src.branding.domain.logo import MAX_UPLOAD_BYTES
from src.branding.infrastructure.http.body_cap import LogoBodyCap

CHUNK = 64 * 1024
LOGO = "/api/v2/workspaces/acme/branding/logo"


def _scope(path=LOGO, headers=()):
    return {"type": "http", "method": "PUT", "path": path, "headers": list(headers)}


async def _reading_app(scope, receive, send):
    """Reads every chunk, as multipart parsing would, then answers 200."""
    while (await receive())["type"] != "http.disconnect":
        pass
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})


def _run(scope, chunks):
    pulled, sent = [], []

    async def receive():
        pulled.append(1)
        if len(pulled) > chunks:
            return {"type": "http.disconnect"}
        return {"type": "http.request", "body": b"x" * CHUNK, "more_body": True}

    async def send(message):
        sent.append(message)

    asyncio.run(LogoBodyCap(_reading_app)(scope, receive, send))
    statuses = [m["status"] for m in sent if m["type"] == "http.response.start"]
    return statuses, len(pulled)


def test_a_declared_oversized_body_is_refused_unread():
    headers = [(b"content-length", str(MAX_UPLOAD_BYTES + 1).encode())]
    assert _run(_scope(headers=headers), chunks=1000) == ([413], 0)


def test_a_chunked_body_is_cut_at_the_cap():
    statuses, pulled = _run(_scope(), chunks=1000)
    assert statuses == [413]
    assert pulled == MAX_UPLOAD_BYTES // CHUNK + 1  # stopped right after the cap


def test_a_small_upload_and_other_routes_pass():
    assert _run(_scope(), chunks=3)[0] == [200]
    assert _run(_scope(path="/api/v2/workspaces/acme/branding"), chunks=1000)[0] == [200]
    bad = [(b"content-length", b"12abc")]
    assert _run(_scope(headers=bad), chunks=1)[0] == [413]
