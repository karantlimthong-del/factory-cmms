"""Module 7: Security, RBAC User Admin, LINE Messaging, IIoT/MQTT Telemetry & ERP Integration API."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query

from app.database import db_session
from app.schemas import (
    ChangePasswordRequest,
    IntegrationConfigUpdate,
    IoTTelemetryIn,
    LineTestRequest,
    LoginRequest,
    UserCreate,
    UserUpdate,
)
from app.security import (
    ROLE_PERMISSIONS,
    create_access_token,
    decode_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from app.services.integrations import (
    dispatch_line_notification,
    get_integration_config,
    log_integration_event,
)
from app.services.pm_engine import evaluate_all_triggers
from app.services.wideiot_service import ingest_wideiot_payload, mqtt_worker

router = APIRouter(tags=["Module 7: Security, Admin & Integration"])


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ── Authentication & Session ──────────────────────────────────────────────────
@router.post("/api/auth/login")
def login(payload: LoginRequest) -> dict:
    """Authenticate user with username/password and return signed Bearer token + RBAC profile."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ? AND is_active = 1",
            (payload.username.strip(),),
        ).fetchone()
    if not row or not verify_password(payload.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    user = {
        "user_id": row["user_id"],
        "username": row["username"],
        "full_name": row["full_name"],
        "email": row["email"],
        "role": row["role"],
        "permissions": sorted(ROLE_PERMISSIONS.get(row["role"], set())),
    }
    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.get("/api/auth/me")
def get_me(user: dict = Depends(get_current_user)) -> dict:
    """Return currently active authenticated user and RBAC permissions."""
    return user


@router.get("/api/auth/session")
def check_auth_session(authorization: str | None = Header(default=None)) -> dict:
    """Strict session check for the Login Page: requires a valid Bearer token (returns 401 otherwise)."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Authentication required.")
    token = authorization[7:].strip()
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired session token.")
    with db_session() as conn:
        row = conn.execute(
            "SELECT user_id, username, full_name, email, role, is_active FROM users WHERE user_id = ? AND is_active = 1",
            (int(payload["uid"]),),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="User account not found or inactive.")
    u = dict(row)
    u["permissions"] = sorted(ROLE_PERMISSIONS.get(u["role"], set()))
    return u


@router.post("/api/auth/logout")
def logout() -> dict:
    """Acknowledge client sign-out."""
    return {"logged_out": True}


@router.post("/api/auth/change-password")
def change_own_password(
    payload: ChangePasswordRequest,
    user: dict = Depends(get_current_user),
) -> dict:
    """Allow an authenticated user to change their own password."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE user_id = ?",
            (user["user_id"],),
        ).fetchone()
        if not row or not verify_password(payload.current_password, row["password_hash"]):
            raise HTTPException(status_code=400, detail="รหัสผ่านปัจจุบันไม่ถูกต้อง (Incorrect current password).")
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE user_id = ?",
            (hash_password(payload.new_password), user["user_id"]),
        )
    return {"updated": True}


# ── RBAC User Management ──────────────────────────────────────────────────────
@router.get("/api/admin/users")
def list_users(_user: dict = Depends(get_current_user)) -> list[dict]:
    """List RBAC system users (passwords excluded)."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT user_id, username, full_name, email, role, is_active, created_at FROM users ORDER BY user_id ASC"
        ).fetchall()
        return [{**dict(r), "is_active": bool(r["is_active"])} for r in rows]


@router.post("/api/admin/users", status_code=201)
def create_user(
    payload: UserCreate,
    _user: dict = Depends(require_roles("Admin")),
) -> dict:
    """Create a new RBAC user account."""
    now = _now()
    with db_session() as conn:
        try:
            cur = conn.execute(
                """
                INSERT INTO users (username, full_name, email, password_hash, role, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    payload.username.strip().lower(),
                    payload.full_name.strip(),
                    payload.email.strip(),
                    hash_password(payload.password),
                    payload.role,
                    now,
                ),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Username already exists.")
        row = conn.execute(
            "SELECT user_id, username, full_name, email, role, is_active, created_at FROM users WHERE user_id = ?",
            (cur.lastrowid,),
        ).fetchone()
        return {**dict(row), "is_active": bool(row["is_active"])}


@router.put("/api/admin/users/{user_id}")
def update_user(
    user_id: int,
    payload: UserUpdate,
    _user: dict = Depends(require_roles("Admin")),
) -> dict:
    """Update user role, status, or password."""
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided.")
    if "password" in updates:
        updates["password_hash"] = hash_password(updates.pop("password"))
    if "is_active" in updates and updates["is_active"] is not None:
        updates["is_active"] = 1 if updates["is_active"] else 0
    set_sql = ", ".join(f"{k} = ?" for k in updates.keys())
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM users WHERE user_id = ?", (user_id,)).fetchone():
            raise HTTPException(status_code=404, detail="User not found.")
        conn.execute(f"UPDATE users SET {set_sql} WHERE user_id = ?", [*updates.values(), user_id])
        row = conn.execute(
            "SELECT user_id, username, full_name, email, role, is_active, created_at FROM users WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        return {**dict(row), "is_active": bool(row["is_active"])}


@router.delete("/api/admin/users/{user_id}")
def delete_user(
    user_id: int,
    current: dict = Depends(require_roles("Admin")),
) -> dict:
    """Delete a user account (cannot delete yourself)."""
    if current["user_id"] == user_id:
        raise HTTPException(status_code=400, detail="Cannot delete your own active admin account.")
    with db_session() as conn:
        cur = conn.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="User not found.")
        return {"deleted": True, "user_id": user_id}


# ── Integration Configs & Audit Logs ──────────────────────────────────────────
@router.get("/api/integrations/configs")
def list_integration_configs(_user: dict = Depends(get_current_user)) -> dict:
    """Return LINE Messaging, IIoT/MQTT, and ERP Webhook configuration blocks."""
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM integration_configs ORDER BY config_key ASC").fetchall()
    result = {}
    for r in rows:
        try:
            cfg = json.loads(r["config_value"] or "{}")
        except json.JSONDecodeError:
            cfg = {}
        result[r["config_key"]] = {
            "is_enabled": bool(r["is_enabled"]),
            "config_value": cfg,
            "updated_at": r["updated_at"],
        }
    return result


@router.put("/api/integrations/configs/{config_key}")
def update_integration_config(
    config_key: str,
    payload: IntegrationConfigUpdate,
    _user: dict = Depends(require_roles("Admin")),
) -> dict:
    """Save integration configuration (line_messaging, iot_mqtt, erp_webhook)."""
    now = _now()
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO integration_configs (config_key, config_value, is_enabled, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(config_key) DO UPDATE SET
                config_value = excluded.config_value,
                is_enabled = excluded.is_enabled,
                updated_at = excluded.updated_at
            """,
            (config_key, json.dumps(payload.config_value, ensure_ascii=False), 1 if payload.is_enabled else 0, now),
        )
    mqtt_state = mqtt_worker.reload_from_db() if config_key == "iot_mqtt" else None
    return {"config_key": config_key, "is_enabled": payload.is_enabled, "updated_at": now, "mqtt_status": mqtt_state}


@router.get("/api/integrations/logs")
def list_integration_logs(limit: int = Query(default=40, ge=1, le=200)) -> list[dict]:
    """Return chronological LINE, IIoT/MQTT, and ERP integration event logs."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM integration_logs ORDER BY log_id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/api/integrations/line/test")
def test_line_messaging(
    payload: LineTestRequest,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Send a test push message through LINE Messaging API (or record DryRun if token unset)."""
    with db_session() as conn:
        return dispatch_line_notification(conn, "line.test", payload.message)


# ── WideIOT Industrial Gateway Webhook & Live MQTT Status ────────────────────
@router.post("/api/integrations/wideiot/webhook")
def receive_wideiot_webhook(
    payload: dict = Body(...),
    topic: str = Query(default=""),
    token: str = Query(default=""),
    x_gateway_token: str | None = Header(default=None),
) -> dict:
    """Receive real W-JSON telemetry directly from a WideIOT Gateway (HTTP POST or MQTT Bridge)."""
    with db_session() as conn:
        _, cfg = get_integration_config(conn, "iot_mqtt")
        expected_token = (cfg.get("gateway_token") or "").strip()
        provided_token = (x_gateway_token or token or "").strip()
        if expected_token and provided_token != expected_token:
            raise HTTPException(status_code=401, detail="Invalid WideIOT gateway token.")

        result = ingest_wideiot_payload(
            conn,
            payload,
            mqtt_topic=topic.strip(),
            source=f"MQTT-Bridge:{topic}" if topic else "WideIOT-HTTP-Webhook",
        )
        if not result["matched"]:
            raise HTTPException(status_code=404, detail=result["detail"])
        return result


@router.get("/api/integrations/wideiot/status")
def get_wideiot_gateway_status(_user: dict = Depends(get_current_user)) -> dict:
    """Return built-in MQTT subscriber health and WideIOT-linked asset counts."""
    with db_session() as conn:
        linked = conn.execute("SELECT COUNT(*) FROM assets WHERE wideiot_enabled = 1").fetchone()[0]
        active_seen = conn.execute(
            "SELECT COUNT(*) FROM assets WHERE wideiot_enabled = 1 AND wideiot_last_seen != ''"
        ).fetchone()[0]
    return {
        "mqtt": mqtt_worker.get_status(),
        "linked_assets": linked,
        "reporting_assets": active_seen,
    }


# ── IIoT / MQTT / PLC Telemetry Ingestion -> Auto PdM / Meter PM ─────────────
@router.post("/api/integrations/iot/telemetry")
def ingest_iot_telemetry(payload: IoTTelemetryIn) -> dict:
    """Receive IIoT/PLC/MQTT sensor telemetry, update asset_meters, and auto-trigger PdM/Meter WOs."""
    now = _now()
    with db_session() as conn:
        asset = conn.execute(
            "SELECT * FROM assets WHERE UPPER(asset_code) = UPPER(?)",
            (payload.asset_code.strip(),),
        ).fetchone()
        if not asset:
            raise HTTPException(status_code=404, detail=f"Asset '{payload.asset_code}' not found.")

        meter = conn.execute(
            "SELECT * FROM asset_meters WHERE asset_id = ? AND LOWER(meter_type) = LOWER(?)",
            (asset["asset_id"], payload.meter_type.strip()),
        ).fetchone()
        if meter:
            conn.execute(
                "UPDATE asset_meters SET current_reading = ?, updated_at = ? WHERE meter_id = ?",
                (payload.value, now, meter["meter_id"]),
            )
            meter_id = meter["meter_id"]
            unit = payload.unit or meter["unit"]
        else:
            unit = payload.unit or "unit"
            cur = conn.execute(
                "INSERT INTO asset_meters (asset_id, meter_type, current_reading, unit, updated_at) VALUES (?, ?, ?, ?, ?)",
                (asset["asset_id"], payload.meter_type.strip(), payload.value, unit, now),
            )
            meter_id = cur.lastrowid

        triggered = evaluate_all_triggers(conn, asset_id=asset["asset_id"])
        if any(t["wo_type"] == "PdM" for t in triggered) and asset["status"] == "Running":
            conn.execute(
                "UPDATE assets SET status = 'Warning', updated_at = ? WHERE asset_id = ?",
                (now, asset["asset_id"]),
            )

        summary = (
            f"Updated {payload.meter_type}={payload.value} {unit} on {asset['asset_code']}. "
            f"Auto-triggered WOs: {len(triggered)}"
        )
        log_integration_event(
            conn,
            "IoT",
            "iot.telemetry",
            "Success",
            payload.model_dump(),
            summary,
        )
        return {
            "asset_code": asset["asset_code"],
            "meter_id": meter_id,
            "meter_type": payload.meter_type,
            "current_reading": payload.value,
            "unit": unit,
            "triggered_work_orders": triggered,
        }


# ── ERP Cost Center Summary API (SAP / Odoo Integration) ──────────────────────
@router.get("/api/integrations/erp/cost-summary")
def get_erp_cost_summary() -> dict:
    """Structured maintenance accounting feed grouped by Cost Center for ERP (SAP/Odoo) sync."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT l.cost_center, l.name AS location_name,
                   COUNT(w.wo_id) AS wo_count,
                   COALESCE(ROUND(SUM(w.labor_cost), 2), 0.0) AS labor_cost,
                   COALESCE(ROUND(SUM(w.parts_cost), 2), 0.0) AS parts_cost,
                   COALESCE(ROUND(SUM(w.labor_cost + w.parts_cost), 2), 0.0) AS total_cost
            FROM locations l
            LEFT JOIN assets a ON a.location_id = l.location_id
            LEFT JOIN work_orders w ON w.asset_id = a.asset_id
            WHERE l.cost_center != ''
            GROUP BY l.cost_center, l.name
            ORDER BY l.cost_center ASC
            """
        ).fetchall()
        return {
            "generated_at": _now(),
            "currency": "THB",
            "cost_centers": [dict(r) for r in rows],
        }
