# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The live log of a task, as the worker publishes it: a Redis channel per task id. The
channel name is no secret: the caller has checked the task is the reader's."""

import redis.asyncio as aioredis

from config.api import settings

# Where sld-worker publishes each output line (domain/services/command.py).
LOG_DB = 15


async def tail(task_id: str):
    """SSE lines of a task's live output; a comment every 15 s keeps proxies open."""
    client = aioredis.Redis(host=settings.CACHE_SERVER, port=6379, db=LOG_DB, decode_responses=True)
    pubsub = client.pubsub()
    await pubsub.subscribe(task_id)
    try:
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=15)
            if message is None:
                yield ": keep-alive\n\n"
                continue
            yield f"data: {message['data']}\n\n"
    finally:
        await pubsub.unsubscribe(task_id)
        await pubsub.aclose()
        await client.aclose()
