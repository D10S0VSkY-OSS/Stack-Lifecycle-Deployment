# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Thin client to sld_notifications. Posts an approval request to the
notifications microservice, authenticating as this service (sld-worker). Reads
NOTIFY_URL / NOTIFY_SERVICE_KEY / from the env. Best-effort: never raises into
the calling task — a failed notification must not fail the import."""

import json
import logging
import os
import urllib.request

logger = logging.getLogger(__name__)


def notify_approval(
    *,
    notification_id: str,
    recipient_upn: str,
    title: str,
    body: str,
    approve_url: str = "",
    channels: list | None = None,
) -> bool:
    base = (os.getenv("NOTIFY_URL") or "").rstrip("/")
    if not base:
        logger.warning("NOTIFY_URL not set; skipping approval notification")
        return False
    if not recipient_upn:
        logger.warning("no recipient (initiator) for approval notification; skipping")
        return False

    payload = {
        "id": notification_id,
        "event": "import.approval_required",
        "level": "warn",
        "title": title,
        "body": body,
        "recipient": {"upn": recipient_upn},  # the user who initiated the action
        "actions": ([{"label": "Aprobar", "url": approve_url}] if approve_url else []),
        "channels": channels or [],
    }
    req = urllib.request.Request(
        f"{base}/v1/notifications",
        data=json.dumps(payload).encode(),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    key = os.getenv("NOTIFY_SERVICE_KEY")
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return 200 <= resp.status < 300
    except Exception as err:  # noqa: BLE001 — best-effort
        logger.warning("approval notification failed: %s", err)
        return False
