# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Platform settings store + resolver.

A stored value always takes precedence over the matching environment variable
(settings predominate), which in turn falls back to a default. The CATALOG
declares the editable keys grouped by tab/category for the Settings UI.
"""

import datetime
import os

from sqlalchemy.orm import Session

import src.appsettings.infrastructure.models as models

# key, category (tab), label, is_secret, encrypt. Keys match the env var names so
# the env acts as the fallback when no stored value exists.
#  - secret=True  → masked in the UI.
#  - encrypt=True → stored ENCRYPTED at rest (Fernet vault) and decrypted by
#    resolve(); used for integration/credential secrets.
CATALOG = [
    {"key": "SLD_BRAND_NAME", "category": "general", "label": "Application name", "secret": False},
    {
        "key": "SLD_EXTERNAL_DNS_API",
        "category": "general",
        "label": "External API docs URL",
        "secret": False,
    },
    {
        "key": "SLD_DEFAULT_SCANNER",
        "category": "general",
        "label": "Default scanner for infrastructure code",
        "secret": False,
    },
    {
        "key": "SLD_APPLY_GATE",
        "category": "general",
        "label": "Apply gate on security/cost (off / warn / enforce) — 'enforce' blocks an apply with critical/high findings or over-budget; the Infrastructure role can override",
        "secret": False,
    },
    # ---- Eventing: deployment lifecycle events → webhooks + message buses -----
    {
        "key": "SLD_EVENTING_ENABLED",
        "category": "eventing",
        "label": "Enable deployment lifecycle events (1/true)",
        "secret": False,
    },
    {
        "key": "SLD_WEBHOOK_DEFAULT_URL",
        "category": "eventing",
        "label": "Global webhook URL (optional; per-deployment URLs also supported)",
        "secret": False,
    },
    {
        "key": "SLD_WEBHOOK_HMAC_SECRET",
        "category": "eventing",
        "label": "Webhook HMAC signing secret (X-SLD-Signature)",
        "secret": True,
        "encrypt": True,
    },
    {
        "key": "SLD_KAFKA_BOOTSTRAP_SERVERS",
        "category": "eventing",
        "label": "Kafka bootstrap servers (host:port,host:port)",
        "secret": False,
    },
    {
        "key": "SLD_KAFKA_TOPIC",
        "category": "eventing",
        "label": "Kafka topic (default sld.deployments)",
        "secret": False,
    },
    {
        "key": "SLD_KAFKA_SECURITY_PROTOCOL",
        "category": "eventing",
        "label": "Kafka security protocol (PLAINTEXT/SASL_SSL/SSL)",
        "secret": False,
    },
    {
        "key": "SLD_KAFKA_SASL_MECHANISM",
        "category": "eventing",
        "label": "Kafka SASL mechanism (PLAIN/SCRAM-SHA-512)",
        "secret": False,
    },
    {
        "key": "SLD_KAFKA_SASL_USERNAME",
        "category": "eventing",
        "label": "Kafka SASL username",
        "secret": False,
    },
    {
        "key": "SLD_KAFKA_SASL_PASSWORD",
        "category": "eventing",
        "label": "Kafka SASL password",
        "secret": True,
        "encrypt": True,
    },
    {
        "key": "SLD_PUBSUB_PROJECT",
        "category": "eventing",
        "label": "GCP Pub/Sub project id",
        "secret": False,
    },
    {
        "key": "SLD_PUBSUB_TOPIC",
        "category": "eventing",
        "label": "GCP Pub/Sub topic id",
        "secret": False,
    },
    {
        "key": "SLD_PUBSUB_CREDENTIALS_JSON",
        "category": "eventing",
        "label": "GCP service-account JSON (Pub/Sub Publisher)",
        "secret": True,
        "encrypt": True,
    },
    {
        "key": "SLD_EVENTBRIDGE_BUS",
        "category": "eventing",
        "label": "AWS EventBridge bus name (default 'default')",
        "secret": False,
    },
    {
        "key": "SLD_EVENTBRIDGE_REGION",
        "category": "eventing",
        "label": "AWS EventBridge region",
        "secret": False,
    },
    {
        "key": "SLD_EVENTBRIDGE_SOURCE",
        "category": "eventing",
        "label": "EventBridge event source (default sld)",
        "secret": False,
    },
    {
        "key": "SLD_EVENTBRIDGE_ACCESS_KEY_ID",
        "category": "eventing",
        "label": "EventBridge access key id (needs events:PutEvents)",
        "secret": False,
    },
    {
        "key": "SLD_EVENTBRIDGE_SECRET_ACCESS_KEY",
        "category": "eventing",
        "label": "EventBridge secret access key",
        "secret": True,
        "encrypt": True,
    },
    # ---- Plan cost estimates: the built-in price book, a price API or Coin ----
    {
        "key": "SLD_COST_ESTIMATOR",
        "category": "costs",
        "label": "Plan cost estimator (builtin / price-api / coin); anything else keeps the built-in",
        "secret": False,
    },
    {
        "key": "SLD_PRICE_API_URL",
        "category": "costs",
        "label": "Price API URL (https://… or an internal service name)",
        "secret": False,
    },
    {
        "key": "SLD_PRICE_API_KEY",
        "category": "costs",
        "label": "Price API key",
        "secret": True,
        "encrypt": True,
    },
    {
        "key": "SLD_COIN_URL",
        "category": "costs",
        "label": "Coin API URL (https://…)",
        "secret": False,
    },
    {
        "key": "SLD_COIN_WORKSPACE_ID",
        "category": "costs",
        "label": "Coin workspace id",
        "secret": False,
    },
    {
        "key": "SLD_COIN_API_KEY",
        "category": "costs",
        "label": "Coin agent key (only the iac:estimate permission)",
        "secret": True,
        "encrypt": True,
    },
    # ---- FinOps recommenders (read-only cloud recommendations) ---------------
    {
        "key": "SLD_RECO_AWS_ENABLED",
        "category": "recommenders",
        "label": "Enable AWS cost recommendations (Cost Explorer rightsizing/savings)",
        "secret": False,
    },
    {
        "key": "SLD_RECO_TRUSTED_ADVISOR",
        "category": "recommenders",
        "label": "Include AWS Trusted Advisor checks (needs Business/Enterprise Support)",
        "secret": False,
    },
    {
        "key": "SLD_RECO_GCP_ENABLED",
        "category": "recommenders",
        "label": "Enable GCP Active Assist (Recommender)",
        "secret": False,
    },
    {
        "key": "SLD_RECO_GCP_PROJECT",
        "category": "recommenders",
        "label": "GCP project id for Recommender",
        "secret": False,
    },
    {
        "key": "SLD_RECO_GCP_CREDENTIALS_JSON",
        "category": "recommenders",
        "label": "GCP service-account JSON (Recommender Viewer)",
        "secret": True,
        "encrypt": True,
    },
]
_KEYS = {c["key"] for c in CATALOG}
_SECRET_KEYS = {c["key"] for c in CATALOG if c.get("secret")}
_ENCRYPT_KEYS = {c["key"] for c in CATALOG if c.get("encrypt")}


def _encrypt(value: str) -> str:
    """Encrypt a value with the platform vault; on any failure store as-is so a
    misconfigured vault never loses the value (best-effort hardening)."""
    try:
        from src.shared.security.vault import encrypt

        return encrypt(value)
    except Exception:
        return value


def _decrypt(value: str) -> str:
    """Decrypt a vault-encrypted value; if it isn't a valid token (e.g. legacy
    plaintext written before encryption was enabled), return it unchanged."""
    try:
        from src.shared.security.vault import decrypt

        return decrypt(value)
    except Exception:
        return value


def get_all(db: Session) -> dict:
    return {row.key: row.value for row in db.query(models.AppSetting).all()}


def upsert_many(db: Session, items: dict):
    now = datetime.datetime.now()
    for key, value in items.items():
        if key not in _KEYS:
            continue
        # Encrypt at rest for flagged credential keys (never store empty as encrypted).
        stored = _encrypt(value) if (key in _ENCRYPT_KEYS and value) else value
        row = db.query(models.AppSetting).filter(models.AppSetting.key == key).first()
        cat = next((c["category"] for c in CATALOG if c["key"] == key), None)
        sec = key in _SECRET_KEYS
        if row is None:
            db.add(
                models.AppSetting(
                    key=key, value=stored, category=cat, is_secret=sec, updated_at=now
                )
            )
        else:
            row.value = stored
            row.updated_at = now
    db.commit()


def resolve(db: Session, key: str, default: str | None = None) -> str | None:
    """Stored value (if non-empty) wins; else the env var; else the default.
    Encrypted keys are transparently decrypted (best-effort)."""
    try:
        row = db.query(models.AppSetting).filter(models.AppSetting.key == key).first()
        if row is not None and row.value not in (None, ""):
            return _decrypt(row.value) if key in _ENCRYPT_KEYS else row.value
    except Exception:
        pass
    return os.getenv(key, default)
