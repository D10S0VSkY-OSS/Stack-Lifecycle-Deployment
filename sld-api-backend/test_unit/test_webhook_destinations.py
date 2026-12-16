# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Each provider's adapter: what it sends, what it refuses and what it never shows."""

import base64
import hashlib
import hmac
import json
import os
from urllib.parse import parse_qs, unquote_plus

import jwt
import pytest
from botocore.exceptions import ClientError
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from src.shared_kernel.domain.clock import utc_now
from src.tenancy.infrastructure.models import WorkspaceRow
from src.tenancy.infrastructure.v1_scope import bind_workspace
from src.webhooks.domain.destination import Message, NotDelivered
from src.webhooks.domain.template import rendered
from src.webhooks.infrastructure import delivery
from src.webhooks.infrastructure.destinations import (
    DESTINATIONS,
    event_hubs,
    eventbridge,
    kafka,
    pubsub,
    webhook,
)

EVENT = {"event": "deployment.apply.failed", "deployment": {"id": 31, "name": 'a "b"\n'}}
MESSAGE = Message(b'{"a": 1}', "drift.detected", "7", "1700000000", None)
PRIVATE = rsa.generate_private_key(public_exponent=65537, key_size=2048)
KEYFILE = {
    "type": "service_account",
    "client_email": "sld@p.iam.gserviceaccount.com",
    "private_key_id": "k1",
    "private_key": PRIVATE.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode(),
    "token_uri": "https://evil.example/token",
}
HUBS = (
    "Endpoint=sb://acme-events.servicebus.windows.net/;SharedAccessKeyName=send;"
    "SharedAccessKey=s3cretkey=;EntityPath=sld"
)
TO = {
    "webhook": {"url": "https://1.1.1.1/x?t=s3cret", "headers": {"Authorization": "s3cret"}},
    "kafka": {"servers": "1.1.1.1:9093", "topic": "sld", "username": "u", "password": "s3cret"},
    "pubsub": {"project": "my-project", "topic": "sld", "keyfile": json.dumps(KEYFILE)},
    "event_hubs": {"connection_string": HUBS},
    "eventbridge": {
        "region": "eu-west-1",
        "access_key_id": "AKIAEXAMPLEEXAMPLE",
        "secret_access_key": "s3cret-s3cret-s3cret",
    },
}
SHOWN = {
    "webhook": "1.1.1.1",
    "kafka": "1.1.1.1/sld",
    "pubsub": "my-project/sld",
    "event_hubs": "acme-events.servicebus.windows.net/sld",
    "eventbridge": "eu-west-1/default",
}


def _create(acme, kind, **changes):
    body = {"name": kind, "topics": ["drift.detected"], "destination": {"kind": kind} | TO[kind]}
    body["destination"] |= changes
    return acme["call"]("alice", "POST", "/webhooks", body)


@pytest.fixture
def posted(monkeypatch):
    calls = []

    def post(url, body, headers):
        calls.append((url, body, headers))
        return 201

    for module in (webhook, pubsub, event_hubs):
        monkeypatch.setattr(module, "post", post)
    return calls


@pytest.mark.parametrize("kind", list(TO))
def test_a_destination_is_kept_without_showing_its_credentials(acme, kind):
    made = _create(acme, kind)
    assert made.status_code == 201, made.text
    told = made.json()
    assert (told["kind"], told["target"]) == (kind, SHOWN[kind])
    assert bool(told["secret"]) is (kind == "webhook")
    listed = acme["call"]("alice", "GET", "/webhooks").text
    assert "s3cret" not in listed and "PRIVATE KEY" not in listed


@pytest.mark.parametrize(
    ("kind", "changes"),
    [
        ("webhook", {"headers": {"Host": "x"}}),
        ("webhook", {"headers": {"content-length": "1"}}),
        ("webhook", {"headers": {"X-SLD-Signature": "x"}}),
        ("webhook", {"headers": {"X-A": "1\r\nX-B: 2"}}),
        ("webhook", {"headers": {"X-A": "1", "x-a": "2"}}),
        ("kafka", {"servers": "10.0.0.5:9092"}),
        ("kafka", {"servers": "1.1.1.1:9092", "tls": False, "username": None, "password": None}),
        ("kafka", {"tls": False}),
        ("kafka", {"password": None}),
        ("pubsub", {"keyfile": '{"type": "external_account"}'}),
        ("pubsub", {"project": "a/../b"}),
        ("event_hubs", {"connection_string": HUBS.replace("windows.net", "evil.example")}),
        ("event_hubs", {"connection_string": HUBS.replace(";EntityPath=sld", "")}),
        ("eventbridge", {"region": "eu-west-1.evil.example"}),
        ("eventbridge", {"access_key_id": ""}),
    ],
)
def test_a_bad_destination_is_refused_and_its_secret_not_echoed(acme, kind, changes):
    refused = _create(acme, kind, **changes)
    assert refused.status_code == 422, refused.text
    assert "s3cret" not in refused.text


def test_a_template_shapes_the_body_and_an_event_cannot_break_it():
    template = '{"text": "{{deployment.name}} {{ event }}{{no.such}}", "id": "{{deployment.id}}"}'
    body = json.loads(rendered(template, EVENT))
    assert body == {"text": 'a "b"\n deployment.apply.failed', "id": 31}
    assert json.loads(rendered(None, EVENT)) == EVENT


@pytest.mark.parametrize("template", ["{", "[]", '"x"'])
def test_a_template_that_is_not_an_object_is_refused(acme, template):
    body = {"name": "x", "topics": ["drift.detected"], "template": template}
    body["destination"] = {"kind": "webhook"} | TO["webhook"]
    assert acme["call"]("alice", "POST", "/webhooks", body).status_code == 422


def test_own_headers_travel_and_the_signature_covers_the_shaped_body(acme, sqlite_db, posted):
    bind_workspace(sqlite_db, sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one().id)
    body = {"name": "x", "topics": ["drift.detected"], "template": '{"text": "{{event}}"}'}
    body["destination"] = {"kind": "webhook"} | TO["webhook"]
    hook = acme["call"]("alice", "POST", "/webhooks", body).json()
    acme["call"]("alice", "POST", f"/webhooks/{hook['id']}/tests")
    assert delivery.deliver_due(sqlite_db, utc_now(), lambda: True) == 1
    ((_, sent, headers),) = posted
    assert json.loads(sent) == {"text": "webhook.test"} and headers["Authorization"] == "s3cret"
    signed = f"{headers['X-SLD-Timestamp']}.".encode() + sent
    expected = hmac.new(hook["secret"].encode(), signed, hashlib.sha256).hexdigest()
    assert headers["X-SLD-Signature"] == f"sha256={expected}"


def test_any_library_error_is_a_failed_try_not_an_endless_one(acme, sqlite_db):
    bind_workspace(sqlite_db, sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one().id)
    hook = _create(acme, "kafka").json()
    acme["call"]("alice", "POST", f"/webhooks/{hook['id']}/tests")

    def broken(*_args):
        raise RuntimeError("cannot log in as u / s3cret")

    delivery.deliver_due(sqlite_db, utc_now(), lambda: True, broken)
    (told,) = acme["call"]("alice", "GET", f"/webhooks/{hook['id']}/deliveries").json()["items"]
    assert (told["attempts"], told["error"]) == (1, "RuntimeError")


def test_pubsub_signs_its_own_token_and_ignores_the_keyfiles_token_uri(posted):
    assert DESTINATIONS["pubsub"].send(TO["pubsub"], MESSAGE) == 201
    ((url, body, headers),) = posted
    assert url == "https://pubsub.googleapis.com/v1/projects/my-project/topics/sld:publish"
    (message,) = json.loads(body)["messages"]
    assert base64.b64decode(message["data"]) == MESSAGE.body
    assert message["attributes"]["X-SLD-Delivery"] == "7"
    token = headers["Authorization"].removeprefix("Bearer ")
    claims = jwt.decode(token, PRIVATE.public_key(), ["RS256"], audience=pubsub.HOST)
    assert claims["iss"] == claims["sub"] == KEYFILE["client_email"]
    assert jwt.get_unverified_header(token)["kid"] == "k1"


def test_event_hubs_gets_a_token_for_that_hub_only(posted):
    DESTINATIONS["event_hubs"].send(TO["event_hubs"] | {"hub": None}, MESSAGE)
    ((url, body, headers),) = posted
    resource = "https://acme-events.servicebus.windows.net/sld"
    assert (url, body) == (f"{resource}/messages", MESSAGE.body)
    scheme, _, query = headers["Authorization"].partition(" ")
    token = {k: v[0] for k, v in parse_qs(query).items()}
    assert (scheme, token["sr"], token["skn"]) == ("SharedAccessSignature", resource, "send")
    scope = query.split("&")[0].removeprefix("sr=")
    assert unquote_plus(scope) == resource
    mac = hmac.new(b"s3cretkey=", f"{scope}\n{token['se']}".encode(), hashlib.sha256).digest()
    assert token["sig"] == base64.b64encode(mac).decode()


def test_eventbridge_uses_only_the_destinations_keys(monkeypatch):
    made, answer = [], {"FailedEntryCount": 0, "Entries": [{}]}

    class Client:
        def put_events(self, Entries):  # noqa: N803  AWS's own name
            made.append(Entries[0])
            if isinstance(answer, Exception):
                raise answer
            return answer

    monkeypatch.setattr(
        eventbridge.boto3, "client", lambda name, **kw: made.append((name, kw)) or Client()
    )
    config = TO["eventbridge"] | {"bus": "default"}
    assert DESTINATIONS["eventbridge"].send(config, MESSAGE) is None
    (name, options), entry = made
    assert (name, options["aws_access_key_id"]) == ("events", "AKIAEXAMPLEEXAMPLE")
    assert (entry["DetailType"], entry["Detail"]) == ("drift.detected", '{"a": 1}')
    answer = {"FailedEntryCount": 1, "Entries": [{"ErrorCode": "ThrottlingException"}]}
    with pytest.raises(NotDelivered, match="ThrottlingException"):
        DESTINATIONS["eventbridge"].send(config, MESSAGE)
    answer = ClientError({"Error": {"Code": "AccessDeniedException", "Message": "arn"}}, "Put")
    with pytest.raises(NotDelivered, match="AWS: AccessDeniedException$"):
        DESTINATIONS["eventbridge"].send(config, MESSAGE)


def test_a_broker_on_a_private_address_needs_the_operators_list(monkeypatch):
    """Also the addresses a broker announces: this lookup serves every connection."""
    checked = kafka.KafkaNetSocket("sld-checked://")
    assert isinstance(checked, kafka._CheckedSocket)
    assert checked.dns_lookup("10.0.0.5", 9092) == []
    monkeypatch.setattr(kafka.settings, "KAFKA_ALLOWLIST", ["10.0.0.5:9092"])
    assert checked.dns_lookup("10.0.0.5", 9092)[0][4] == ("10.0.0.5", 9092)
    assert checked.dns_lookup("10.0.0.5", 9093) == []


@pytest.mark.skipif(not os.getenv("SLD_TEST_KAFKA"), reason="SLD_TEST_KAFKA=host:port not set")
def test_a_real_broker_takes_the_event_and_an_unlisted_announced_one_is_not_called(monkeypatch):
    """The test broker announces another name than the one it is reached by
    (SLD_TEST_KAFKA_ANNOUNCED)."""
    from kafka import KafkaConsumer

    server, announced = os.environ["SLD_TEST_KAFKA"], os.environ["SLD_TEST_KAFKA_ANNOUNCED"]
    config = {"servers": server, "topic": "sld", "tls": False, "username": None, "password": None}
    monkeypatch.setattr(kafka.settings, "KAFKA_ALLOWLIST", [server])
    with pytest.raises(Exception, match="(?i)time"):
        DESTINATIONS["kafka"].send(config, MESSAGE)
    monkeypatch.setattr(kafka.settings, "KAFKA_ALLOWLIST", [server, announced])
    DESTINATIONS["kafka"].send(config, MESSAGE)
    reader = KafkaConsumer(
        "sld",
        bootstrap_servers=server,
        auto_offset_reset="earliest",
        consumer_timeout_ms=8000,
    )
    records = list(reader)
    reader.close()
    assert [r.value for r in records] == [MESSAGE.body]
    assert dict(records[0].headers)["X-SLD-Event"] == b"drift.detected"
