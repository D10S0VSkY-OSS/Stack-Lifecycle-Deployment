# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Azure Event Hubs over REST, with a short-lived token made from the connection string."""

import base64
import hashlib
import hmac
import time
from urllib.parse import quote, quote_plus

from src.webhooks.application.destinations import EventHubsTo
from src.webhooks.domain.destination import Message
from src.webhooks.infrastructure.destinations.https import post


def _token(resource: str, key_name: str, key: str) -> str:
    scope, until = quote_plus(resource), int(time.time()) + 600
    mac = hmac.new(key.encode(), f"{scope}\n{until}".encode(), hashlib.sha256).digest()
    signed = quote_plus(base64.b64encode(mac))
    return f"SharedAccessSignature sr={scope}&sig={signed}&se={until}&skn={quote_plus(key_name)}"


class EventHubs:
    def _parts(self, config: dict) -> dict:
        return EventHubsTo.model_validate({"kind": "event_hubs"} | config).parts()

    def target(self, config: dict) -> str:
        parts = self._parts(config)
        return f"{parts['host']}/{parts['hub']}"

    def check(self, config: dict) -> None:
        """Its host is always under servicebus.windows.net."""

    def send(self, config: dict, message: Message) -> int:
        parts = self._parts(config)
        resource = f"https://{parts['host'].lower()}/{quote(parts['hub'])}"
        token = _token(resource, parts["key_name"], parts["key"])
        headers = {"Content-Type": "application/json", "Authorization": token} | message.labels
        return post(f"{resource}/messages", message.body, headers)
