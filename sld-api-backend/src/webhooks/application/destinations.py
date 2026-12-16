# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What each provider needs to be told. Everything here is sealed at rest, and none of it
is optional when it is a credential: the platform never sends with its own identity."""

import json
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
_HEADER = re.compile(r"[A-Za-z0-9!#$%&'*+.^_`|~-]{1,100}")
_VALUE = re.compile(r"[\x20-\x7e]{0,2000}")
# Ours to set, or able to change how the request is framed or routed.
_RESERVED = {
    *("host", "content-type", "content-length", "transfer-encoding", "connection"),
    *("upgrade", "expect", "te", "trailer", "proxy-authorization", "proxy-connection"),
}
_CONNECTION = re.compile(
    r"Endpoint=sb://(?P<host>[a-z0-9][a-z0-9-]{4,48}[a-z0-9]\.servicebus\.windows\.net)/?;"
    r"SharedAccessKeyName=(?P<key_name>[^;]{1,256});SharedAccessKey=(?P<key>[^;]{1,256})"
    r"(;EntityPath=(?P<hub>[^;]+))?;?",
    re.IGNORECASE,
)


class WebhookTo(BaseModel):
    model_config = _STRICT
    kind: Literal["webhook"]
    url: str = Field(min_length=9, max_length=2000, description="https, on a public address")
    headers: dict[str, str] = Field(default_factory=dict, max_length=10)

    @field_validator("headers")
    @classmethod
    def _safe(cls, headers: dict[str, str]) -> dict[str, str]:
        for name, value in headers.items():
            low = name.lower()
            if not _HEADER.fullmatch(name) or low in _RESERVED or low.startswith("x-sld-"):
                raise ValueError("a header name is not valid or is set by the platform")
            if not _VALUE.fullmatch(value):
                raise ValueError("a header value has characters that are not allowed")
        if len({name.lower() for name in headers}) != len(headers):
            raise ValueError("a header is repeated")
        return headers


class KafkaTo(BaseModel):
    model_config = _STRICT
    kind: Literal["kafka"]
    servers: str = Field(
        pattern=r"^[A-Za-z0-9.-]{1,253}:\d{1,5}(\s*,\s*[A-Za-z0-9.-]{1,253}:\d{1,5}){0,9}$",
        max_length=2000,
        description="host:port, separated by commas",
    )
    topic: str = Field(pattern=r"^[A-Za-z0-9._-]{1,249}$")
    tls: bool = Field(default=True, description="off only for hosts in SLD_KAFKA_ALLOWLIST")
    mechanism: Literal["PLAIN", "SCRAM-SHA-256", "SCRAM-SHA-512"] = "PLAIN"
    username: str | None = Field(default=None, max_length=500)
    password: str | None = Field(default=None, max_length=5000)

    @model_validator(mode="after")
    def _fits(self) -> KafkaTo:
        if bool(self.username) != bool(self.password):
            raise ValueError("username and password go together")
        if self.username and not self.tls:
            raise ValueError("a password is only sent over TLS")
        return self


class PubSubTo(BaseModel):
    model_config = _STRICT
    kind: Literal["pubsub"]
    project: str = Field(pattern=r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")
    topic: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9._~+%-]{2,254}$")
    keyfile: str = Field(max_length=10_000, description="JSON key of a service account")

    @field_validator("keyfile")
    @classmethod
    def _service_account(cls, text: str) -> str:
        try:
            key = json.loads(text)
            whole = key["type"] == "service_account" and all(
                isinstance(key[part], str) and key[part]
                for part in ("client_email", "private_key", "private_key_id")
            )
        except ValueError, KeyError, TypeError:
            whole = False
        if not whole:
            raise ValueError("the keyfile is not a service account key")
        return text


class EventHubsTo(BaseModel):
    model_config = _STRICT
    kind: Literal["event_hubs"]
    connection_string: str = Field(max_length=2000)
    hub: str | None = Field(default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,255}$")

    @model_validator(mode="after")
    def _whole(self) -> EventHubsTo:
        parts = self.parts()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,255}", parts["hub"] or ""):
            raise ValueError("name the event hub")
        return self

    def parts(self) -> dict:
        found = _CONNECTION.fullmatch(self.connection_string)
        if not found:
            raise ValueError("the connection string is not one of Event Hubs")
        return found.groupdict() | {"hub": self.hub or found["hub"]}


class EventBridgeTo(BaseModel):
    model_config = _STRICT
    kind: Literal["eventbridge"]
    region: str = Field(pattern=r"^[a-z]{2}(-[a-z]{2,12}){1,2}-\d$")
    bus: str = Field(default="default", pattern=r"^[A-Za-z0-9._/-]{1,256}$")
    access_key_id: str = Field(pattern=r"^[A-Z0-9]{16,128}$")
    secret_access_key: str = Field(min_length=16, max_length=200)


DestinationIn = Annotated[
    WebhookTo | KafkaTo | PubSubTo | EventHubsTo | EventBridgeTo, Field(discriminator="kind")
]
