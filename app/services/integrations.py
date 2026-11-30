"""Module 7 Integration Dispatcher: LINE Messaging API, ERP Webhook, and IoT Audit Logging."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Any, Optional

import httpx


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def get_integration_config(conn: sqlite3.Connection, key: str) -> tuple[bool, dict]:
    """Read integration config JSON and enabled flag."""
    row = conn.execute(
        "SELECT config_value, is_enabled FROM integration_configs WHERE config_key = ?",
        (key,),
    ).fetchone()
    if not row:
        return False, {}
    try:
        cfg = json.loads(row["config_value"] or "{}")
    except json.JSONDecodeError:
        cfg = {}
    return bool(row["is_enabled"]), cfg


def log_integration_event(
    conn: sqlite3.Connection,
    channel: str,
    event_type: str,
    status: str,
    payload: Any,
    response_summary: str = "",
) -> None:
    """Append an audit log row to integration_logs."""
    conn.execute(
        """
        INSERT INTO integration_logs (channel, event_type, status, payload, response_summary, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            channel,
            event_type,
            status,
            json.dumps(payload, ensure_ascii=False) if not isinstance(payload, str) else payload,
            response_summary[:500],
            _now(),
        ),
    )


def dispatch_line_notification(
    conn: sqlite3.Connection,
    event_type: str,
    message: str,
    extra: Optional[dict] = None,
) -> dict:
    """Send a LINE Messaging API push notification (or record a DryRun log if token not configured)."""
    enabled, cfg = get_integration_config(conn, "line_messaging")
    token = (cfg.get("channel_access_token") or "").strip()
    target_id = (cfg.get("target_id") or "").strip()
    payload = {"event": event_type, "to": target_id or "(not-set)", "message": message, **(extra or {})}

    if not enabled:
        log_integration_event(conn, "LINE", event_type, "DryRun", payload, "LINE integration disabled (logged only)")
        return {"status": "DryRun", "detail": "LINE integration is currently disabled; event logged."}

    if not token or not target_id:
        log_integration_event(
            conn, "LINE", event_type, "DryRun", payload, "Missing Channel Access Token or Target Group/User ID"
        )
        return {"status": "DryRun", "detail": "Missing LINE token or target ID; recorded as DryRun."}

    try:
        resp = httpx.post(
            "https://api.line.me/v2/bot/message/push",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"to": target_id, "messages": [{"type": "text", "text": message}]},
            timeout=5.0,
        )
        status = "Success" if 200 <= resp.status_code < 300 else "Failed"
        summary = f"HTTP {resp.status_code}: {resp.text[:200]}"
        log_integration_event(conn, "LINE", event_type, status, payload, summary)
        return {"status": status, "detail": summary}
    except Exception as exc:
        log_integration_event(conn, "LINE", event_type, "Failed", payload, str(exc))
        return {"status": "Failed", "detail": str(exc)}


def dispatch_erp_webhook(
    conn: sqlite3.Connection,
    event_type: str,
    data: dict,
) -> dict:
    """Dispatch an ERP webhook event (SAP/Odoo) or log DryRun when webhook URL is not active."""
    enabled, cfg = get_integration_config(conn, "erp_webhook")
    url = (cfg.get("webhook_url") or "").strip()
    api_key = (cfg.get("api_key") or "").strip()
    payload = {"event": event_type, "timestamp": _now(), "data": data}

    if not enabled or not url:
        log_integration_event(
            conn, "ERP", event_type, "DryRun", payload, "ERP webhook disabled or URL empty (logged only)"
        )
        return {"status": "DryRun", "detail": "ERP webhook not enabled; event recorded in audit log."}

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key

    try:
        resp = httpx.post(url, headers=headers, json=payload, timeout=5.0)
        status = "Success" if 200 <= resp.status_code < 300 else "Failed"
        summary = f"HTTP {resp.status_code}: {resp.text[:200]}"
        log_integration_event(conn, "ERP", event_type, status, payload, summary)
        return {"status": status, "detail": summary}
    except Exception as exc:
        log_integration_event(conn, "ERP", event_type, "Failed", payload, str(exc))
        return {"status": "Failed", "detail": str(exc)}
