"""Production bootstrapper: creates ONLY the initial System Admin account and default integration config slots."""

from __future__ import annotations

import json
import os
from datetime import datetime

from app.database import db_session
from app.security import hash_password


def seed_if_empty() -> bool:
    """Bootstrap initial Admin account and integration config placeholders if database has no users."""
    with db_session() as conn:
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
            return False

        now = datetime.now().isoformat(timespec="seconds")
        admin_user = os.environ.get("CMMS_ADMIN_USERNAME", "admin").strip() or "admin"
        admin_pw = os.environ.get("CMMS_ADMIN_PASSWORD", "Admin@1234")
        admin_name = os.environ.get("CMMS_ADMIN_NAME", "System Administrator").strip()

        conn.execute(
            """
            INSERT INTO users (username, full_name, email, password_hash, role, is_active, created_at)
            VALUES (?, ?, '', ?, 'Admin', 1, ?)
            """,
            (admin_user, admin_name, hash_password(admin_pw), now),
        )

        default_configs = [
            (
                "line_messaging",
                json.dumps({
                    "channel_access_token": "",
                    "target_id": "",
                    "notify_on_request": True,
                    "notify_on_emergency": True,
                    "notify_on_pdm": True,
                    "notify_on_low_stock": True,
                }),
                0,
            ),
            (
                "iot_mqtt",
                json.dumps({
                    "broker_host": "127.0.0.1",
                    "broker_port": 1883,
                    "topic_pattern": "factory/+/telemetry",
                    "auto_trigger_pdm": True,
                }),
                0,
            ),
            (
                "erp_webhook",
                json.dumps({
                    "system": "Odoo / SAP",
                    "webhook_url": "",
                    "api_key": "",
                    "sync_on_wo_close": True,
                    "sync_on_part_issue": True,
                }),
                0,
            ),
        ]
        for key, val, enabled in default_configs:
            conn.execute(
                """
                INSERT OR IGNORE INTO integration_configs (config_key, config_value, is_enabled, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (key, val, enabled, now),
            )
        return True
