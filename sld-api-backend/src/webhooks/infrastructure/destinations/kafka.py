# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Apache Kafka and whatever speaks its protocol.

A broker answers with the addresses of the others and the client goes there, so the
check sits where the library opens each connection, not only on the servers typed in.
"""

import logging
import socket

from kafka import KafkaProducer
from kafka.net.inet import KafkaNetSocket

from config.api import settings
from src.integrations.infrastructure.safe_http import UnsafeEndpoint, public_address
from src.webhooks.domain.destination import Message
from src.webhooks.infrastructure.destinations.https import TIMEOUT

log = logging.getLogger(__name__)
logging.getLogger("kafka").setLevel(logging.WARNING)  # a dozen lines per event otherwise


def trusted(host: str, port: int) -> bool:
    listed, host = set(settings.KAFKA_ALLOWLIST), host.lower()
    return host in listed or f"{host}:{port}" in listed


class _CheckedSocket(KafkaNetSocket):
    """The library picks it by the scheme of proxy_url; there is no proxy."""

    SCHEMES = ("sld-checked",)

    def dns_lookup(self, host, port, raise_error=False):
        try:
            address = public_address(host, port, trusted(host, port))
        except UnsafeEndpoint as refused:
            log.warning("kafka: broker %s:%s refused: %s", host, port, refused)
            return []
        return socket.getaddrinfo(address, port, type=socket.SOCK_STREAM)


def _servers(config: dict) -> list[str]:
    return [server.strip() for server in config["servers"].split(",")]


class Kafka:
    def target(self, config: dict) -> str:
        return f"{_servers(config)[0].rpartition(':')[0]}/{config['topic']}"

    def check(self, config: dict) -> None:
        for server in _servers(config):
            host, _, port = server.rpartition(":")
            listed = trusted(host, int(port))
            if not (config["tls"] or listed):
                raise UnsafeEndpoint("without TLS the host must be in SLD_KAFKA_ALLOWLIST")
            public_address(host, int(port), listed)

    def send(self, config: dict, message: Message) -> None:
        self.check(config)  # DNS or the list may have changed since it was stored
        wait = TIMEOUT * 1000
        login = {}
        if config["username"]:
            login = {
                "sasl_mechanism": config["mechanism"],
                "sasl_plain_username": config["username"],
                "sasl_plain_password": config["password"],
            }
        scheme = "SASL_SSL" if login else "SSL" if config["tls"] else "PLAINTEXT"
        producer = KafkaProducer(
            bootstrap_servers=_servers(config),
            security_protocol=scheme,
            proxy_url="sld-checked://",
            enable_idempotence=False,  # needs a cluster permission; the delivery id covers it
            bootstrap_timeout_ms=wait,
            max_block_ms=wait,
            request_timeout_ms=wait,
            delivery_timeout_ms=wait,
            **login,
        )
        try:
            headers = [(name, value.encode()) for name, value in message.labels.items()]
            producer.send(config["topic"], message.body, headers=headers).get(timeout=TIMEOUT)
        finally:
            producer.close(timeout=1)
