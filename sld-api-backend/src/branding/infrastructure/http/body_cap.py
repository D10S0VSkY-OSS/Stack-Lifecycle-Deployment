# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Cap the logo upload's body before anything parses it (multipart spools whole parts).

A declared Content-Length over the cap answers 413 at once; a chunked body is counted
as it streams and cut at the cap: the app then sees a disconnect and its answer is
dropped, since the 413 has already been sent.
"""

import json

from src.branding.domain.logo import MAX_UPLOAD_BYTES

LOGO_PATH_SUFFIX = "/branding/logo"


def _is_logo_upload(scope) -> bool:
    return (
        scope["type"] == "http"
        and scope["method"] == "PUT"
        and scope["path"].endswith(LOGO_PATH_SUFFIX)
    )


def _declared_too_large(scope, limit: int) -> bool:
    length = dict(scope["headers"]).get(b"content-length")
    if length is None:
        return False
    return not length.isdigit() or int(length) > limit


async def _send_413(send) -> None:
    body = json.dumps(
        {
            "error": {
                "code": "PAYLOAD_TOO_LARGE",
                "message": "the upload is too large",
                "status": 413,
            },
            "detail": "the upload is too large",
        }
    ).encode()
    headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
    await send({"type": "http.response.start", "status": 413, "headers": headers})
    await send({"type": "http.response.body", "body": body})


class LogoBodyCap:
    def __init__(self, app, limit: int = MAX_UPLOAD_BYTES) -> None:
        self.app = app
        self.limit = limit

    async def __call__(self, scope, receive, send) -> None:
        if not _is_logo_upload(scope):
            return await self.app(scope, receive, send)
        if _declared_too_large(scope, self.limit):
            return await _send_413(send)
        state = {"seen": 0, "refused": False}

        async def counted():
            if state["refused"]:
                return {"type": "http.disconnect"}
            message = await receive()
            state["seen"] += len(message.get("body", b""))
            if state["seen"] > self.limit:
                state["refused"] = True
                await _send_413(send)
                return {"type": "http.disconnect"}
            return message

        async def guarded_send(message) -> None:
            if not state["refused"]:
                await send(message)

        try:
            await self.app(scope, counted, guarded_send)
        except Exception:
            if not state["refused"]:
                raise  # only the cut-off request's own failure is expected here
