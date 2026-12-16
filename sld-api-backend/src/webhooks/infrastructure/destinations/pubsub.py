# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Google Cloud Pub/Sub over REST, as the destination's own service account."""

import base64
import json
import time

import jwt

from src.webhooks.domain.destination import Message
from src.webhooks.infrastructure.destinations.https import post

HOST = "https://pubsub.googleapis.com/"


def _token(keyfile: str) -> str:
    """A self-signed token: Google takes it as is, so no second call and no token_uri."""
    key, now = json.loads(keyfile), int(time.time())
    email = key["client_email"]
    claims = {"iss": email, "sub": email, "aud": HOST, "iat": now, "exp": now + 600}
    return jwt.encode(
        claims, key["private_key"], algorithm="RS256", headers={"kid": key["private_key_id"]}
    )


class PubSub:
    def target(self, config: dict) -> str:
        return f"{config['project']}/{config['topic']}"

    def check(self, config: dict) -> None:
        """Its host is fixed."""

    def send(self, config: dict, message: Message) -> int:
        data = base64.b64encode(message.body).decode()
        body = json.dumps({"messages": [{"data": data, "attributes": message.labels}]}).encode()
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {_token(config['keyfile'])}",
        }
        path = f"v1/projects/{config['project']}/topics/{config['topic']}:publish"
        return post(HOST + path, body, headers)
