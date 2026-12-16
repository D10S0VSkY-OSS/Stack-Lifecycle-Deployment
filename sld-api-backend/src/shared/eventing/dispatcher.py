# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Deployment lifecycle event dispatcher.

Fan a single lifecycle event (deployment apply/destroy/plan/drift started or
finished) out to the configured sinks: HTTP webhooks (HMAC-signed), Apache
Kafka, GCP Pub/Sub and AWS EventBridge. Every sink is OPTIONAL and BEST-EFFORT —
a sink that isn't configured is skipped, and any sink error is captured and
returned, never raised, so emitting an event can't break a deployment flow.

All configuration is resolved through the platform Settings store
(``appsettings.resolve`` — DB value overrides env, secrets decrypted), so it is
managed from the dashboard Settings → Eventing tab and stays secure at rest.

Heavy optional deps (kafka, google-cloud-pubsub) are imported lazily so a sink
simply no-ops if its library isn't installed.
"""

import datetime
import hashlib
import hmac
import json
import logging
import time

from config.api import settings
from src.appsettings.infrastructure.repositories import resolve as _resolve

log = logging.getLogger("sld.eventing")

_TRUE = {"1", "true", "yes", "on"}

# Reused Redis client (pooled) so dedup_first doesn't open a new TCP connection
# on every status poll.
_redis_client = None
# 60s-cached "is eventing enabled at all?" flag, so the hot task-status poll does
# ZERO eventing work (no Redis, no extra query) when it's off — which is the
# default. This is what keeps the deployments list fast.
_active_cache = {"on": False, "ts": 0.0}


def _redis():
    global _redis_client
    if _redis_client is None:
        import redis

        _redis_client = redis.Redis(
            host=settings.CACHE_SERVER,  # never the broker: that may be RabbitMQ
            port=6379,
            socket_timeout=2,
        )
    return _redis_client


def eventing_active(db) -> bool:
    """Cheap, 60s-cached check of whether eventing is enabled (SLD_EVENTING_ENABLED).
    Callers on hot paths gate all eventing work on this so it's free when off."""
    now = time.time()
    if now - _active_cache["ts"] < 60:
        return _active_cache["on"]
    _active_cache["on"] = _on(db, "SLD_EVENTING_ENABLED")
    _active_cache["ts"] = now
    return _active_cache["on"]


def dedup_first(key: str, ttl: int = 3600) -> bool:
    """True the FIRST time `key` is seen, False on repeats — so the status-poll
    path (called repeatedly by the UI) emits a 'finished' event exactly once.
    Uses a pooled Redis SETNX (the platform broker); if Redis is unreachable,
    returns True (prefer delivering an event over silently dropping it)."""
    try:
        return bool(_redis().set(f"sld:evt:{key}", "1", nx=True, ex=ttl))
    except Exception:
        return True


def _on(db, key: str) -> bool:
    return (_resolve(db, key, "") or "").strip().lower() in _TRUE


def _cfg(db, key: str, default: str = "") -> str:
    return (_resolve(db, key, default) or "").strip()


def build_event(action: str, status: str, deployment: dict, task_id: str = "") -> dict:
    """Construct the canonical lifecycle event payload."""
    action = (action or "").lower()
    status = (status or "").lower()
    return {
        "event": f"deployment.{action}.{status}",
        "source": "sld",
        "action": action,
        "status": status,
        "task_id": task_id,
        "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
        "deployment": {
            "id": deployment.get("id"),
            "name": deployment.get("name"),
            "squad": deployment.get("squad"),
            "environment": deployment.get("environment"),
            "stack_name": deployment.get("stack_name"),
        },
    }


# --- sinks -----------------------------------------------------------------
def _validate_webhook_url(url: str) -> str:
    """SSRF guard for the user-supplied webhook URL: require http(s) and reject
    any host that resolves to a loopback / private / link-local / reserved IP
    (e.g. 169.254.169.254 cloud metadata, 10/172.16/192.168 internal services).
    Returns "" if safe, else a rejection reason."""
    import ipaddress
    import socket
    from urllib.parse import urlparse

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return f"scheme '{parsed.scheme}' not allowed (use http/https)"
    host = parsed.hostname
    if not host:
        return "missing host"
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
    except Exception as exc:  # noqa: BLE001
        return f"cannot resolve host: {exc}"
    for info in infos:
        ip_str = info[4][0]
        try:
            ip = ipaddress.ip_address(ip_str.split("%")[0])
        except ValueError:
            return f"unresolvable address {ip_str}"
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if (
            ip.is_loopback
            or ip.is_private
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            return f"host resolves to non-public address {ip}"
    return ""


def _send_webhook(url: str, body: bytes, hmac_secret: str) -> dict:
    import requests

    reason = _validate_webhook_url(url)
    if reason:
        return {"error": f"blocked (SSRF guard): {reason}"}
    headers = {"Content-Type": "application/json", "User-Agent": "sld-eventing"}
    if hmac_secret:
        sig = hmac.new(hmac_secret.encode(), body, hashlib.sha256).hexdigest()
        headers["X-SLD-Signature"] = f"sha256={sig}"
    # allow_redirects=False so a 3xx can't bounce the request to an internal target.
    resp = requests.post(url, data=body, headers=headers, timeout=6, allow_redirects=False)
    return {"ok": resp.status_code < 400, "status_code": resp.status_code}


def _send_kafka(db, body: bytes) -> dict:
    servers = _cfg(db, "SLD_KAFKA_BOOTSTRAP_SERVERS")
    if not servers:
        return {"skipped": "no bootstrap servers"}
    from kafka import KafkaProducer  # lazy

    kwargs = {
        "bootstrap_servers": [s.strip() for s in servers.split(",") if s.strip()],
        "security_protocol": _cfg(db, "SLD_KAFKA_SECURITY_PROTOCOL", "PLAINTEXT") or "PLAINTEXT",
        "request_timeout_ms": 6000,
        "bootstrap_timeout_ms": 6000,
        "max_block_ms": 6000,
        "delivery_timeout_ms": 6000,
    }
    user = _cfg(db, "SLD_KAFKA_SASL_USERNAME")
    if user:
        kwargs.update(
            sasl_mechanism=_cfg(db, "SLD_KAFKA_SASL_MECHANISM", "PLAIN") or "PLAIN",
            sasl_plain_username=user,
            sasl_plain_password=_cfg(db, "SLD_KAFKA_SASL_PASSWORD"),
        )
    producer = KafkaProducer(**kwargs)
    try:
        producer.send(_cfg(db, "SLD_KAFKA_TOPIC", "sld.deployments") or "sld.deployments", body)
        producer.flush(timeout=6)
        return {"ok": True}
    finally:
        producer.close(timeout=3)


def _send_pubsub(db, body: bytes) -> dict:
    project = _cfg(db, "SLD_PUBSUB_PROJECT")
    topic = _cfg(db, "SLD_PUBSUB_TOPIC")
    if not (project and topic):
        return {"skipped": "no project/topic"}
    from google.cloud import pubsub_v1  # lazy
    from google.oauth2 import service_account

    creds_json = _cfg(db, "SLD_PUBSUB_CREDENTIALS_JSON")
    if creds_json:
        creds = service_account.Credentials.from_service_account_info(json.loads(creds_json))
        publisher = pubsub_v1.PublisherClient(credentials=creds)
    else:
        publisher = pubsub_v1.PublisherClient()  # ADC
    future = publisher.publish(publisher.topic_path(project, topic), body)
    future.result(timeout=6)
    return {"ok": True}


def _send_eventbridge(db, event: dict) -> dict:
    bus = _cfg(db, "SLD_EVENTBRIDGE_BUS", "default") or "default"
    region = _cfg(db, "SLD_EVENTBRIDGE_REGION")
    if not region:
        return {"skipped": "no region"}
    import boto3

    kwargs = {"region_name": region}
    akid = _cfg(db, "SLD_EVENTBRIDGE_ACCESS_KEY_ID")
    if akid:
        kwargs["aws_access_key_id"] = akid
        kwargs["aws_secret_access_key"] = _cfg(db, "SLD_EVENTBRIDGE_SECRET_ACCESS_KEY")
    client = boto3.client("events", **kwargs)
    resp = client.put_events(
        Entries=[
            {
                "Source": _cfg(db, "SLD_EVENTBRIDGE_SOURCE", "sld") or "sld",
                "DetailType": event.get("event", "deployment.event"),
                "Detail": json.dumps(event),
                "EventBusName": bus,
            }
        ]
    )
    return {"ok": resp.get("FailedEntryCount", 0) == 0}


def dispatch(db, event: dict, extra_webhook_url: str = "") -> dict:
    """Send ``event`` to every configured sink. Returns a per-sink status map.
    Per-deployment webhook (``extra_webhook_url``) always fires when set; the
    global sinks fire only when SLD_EVENTING_ENABLED is on."""
    results: dict = {}
    body = json.dumps(event).encode("utf-8")

    # Webhooks: per-deployment URL + global default URL.
    hmac_secret = _cfg(db, "SLD_WEBHOOK_HMAC_SECRET")
    urls = []
    if extra_webhook_url:
        urls.append(extra_webhook_url)
    global_url = _cfg(db, "SLD_WEBHOOK_DEFAULT_URL")
    if global_url and _on(db, "SLD_EVENTING_ENABLED"):
        urls.append(global_url)
    for url in dict.fromkeys(urls):  # de-dup, keep order
        try:
            results[f"webhook:{url}"] = _send_webhook(url, body, hmac_secret)
        except Exception as exc:  # noqa: BLE001
            results[f"webhook:{url}"] = {"error": f"{type(exc).__name__}: {exc}"}

    # Message buses: only when global eventing is enabled.
    if _on(db, "SLD_EVENTING_ENABLED"):
        for name, fn in (
            ("kafka", lambda: _send_kafka(db, body)),
            ("pubsub", lambda: _send_pubsub(db, body)),
            ("eventbridge", lambda: _send_eventbridge(db, event)),
        ):
            try:
                results[name] = fn()
            except Exception as exc:  # noqa: BLE001
                results[name] = {"error": f"{type(exc).__name__}: {exc}"}

    if results:
        log.info("eventing dispatch %s -> %s", event.get("event"), results)
    return results
