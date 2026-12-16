# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Any https address, with the headers the person adds and our signature."""

from urllib.parse import urlsplit

from src.integrations.infrastructure.safe_http import checked_url
from src.webhooks.domain.destination import Message
from src.webhooks.infrastructure.destinations.https import post


class HttpWebhook:
    def target(self, config: dict) -> str:
        return urlsplit(config["url"]).hostname or ""

    def check(self, config: dict) -> None:
        checked_url(config["url"])

    def send(self, config: dict, message: Message) -> int:
        ours = {"Content-Type": "application/json", **message.labels}
        headers = {"User-Agent": "sld-webhooks"} | config["headers"] | ours
        return post(config["url"], message.body, headers)
