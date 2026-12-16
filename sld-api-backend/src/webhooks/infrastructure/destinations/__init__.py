# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""One adapter per provider. A new one is a module here, its settings in
application/destinations.py and a line in DESTINATIONS."""

from src.webhooks.domain.destination import Destination
from src.webhooks.infrastructure.destinations.event_hubs import EventHubs
from src.webhooks.infrastructure.destinations.eventbridge import EventBridge
from src.webhooks.infrastructure.destinations.kafka import Kafka
from src.webhooks.infrastructure.destinations.pubsub import PubSub
from src.webhooks.infrastructure.destinations.webhook import HttpWebhook

DESTINATIONS: dict[str, Destination] = {
    "webhook": HttpWebhook(),
    "kafka": Kafka(),
    "pubsub": PubSub(),
    "event_hubs": EventHubs(),
    "eventbridge": EventBridge(),
}
