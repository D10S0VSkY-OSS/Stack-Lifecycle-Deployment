# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""AWS EventBridge, always with the destination's own keys."""

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from src.webhooks.domain.destination import Message, NotDelivered
from src.webhooks.infrastructure.destinations.https import TIMEOUT

_ONCE = Config(
    connect_timeout=TIMEOUT, read_timeout=TIMEOUT, retries={"total_max_attempts": 1}
)  # the outbox does the retries


class EventBridge:
    def target(self, config: dict) -> str:
        return f"{config['region']}/{config['bus']}"

    def check(self, config: dict) -> None:
        """Its host comes from the region."""

    def send(self, config: dict, message: Message) -> None:
        client = boto3.client(
            "events",
            region_name=config["region"],
            aws_access_key_id=config["access_key_id"],
            aws_secret_access_key=config["secret_access_key"],
            config=_ONCE,
        )
        entry = {
            "Source": "sld",
            "DetailType": message.event,
            "Detail": message.body.decode(),
            "EventBusName": config["bus"],
        }
        try:
            answer = client.put_events(Entries=[entry])
        except ClientError as refused:
            raise NotDelivered(f"AWS: {refused.response['Error']['Code']}") from None
        if answer["FailedEntryCount"]:
            raise NotDelivered(f"AWS: {answer['Entries'][0].get('ErrorCode', 'refused')}")
