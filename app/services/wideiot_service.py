"""WideIOT Industrial Gateway Ingestion Engine (HTTP/HTTPS W-JSON Webhook + Built-in MQTT Subscriber).

Supports WideIOT WG583 / WG585 / WG783 / WG793 gateway payloads:
- Nested W-JSON (`{"gateway_id": "...", "device_id": "...", "data": {"values": {...}}}` or `{"data": {...}}`)
- Point-table arrays (`{"sn": "...", "points": [{"name": "temp", "val": 45.2, "unit": "C"}]}`)
- Flat key-value JSON telemetry payloads
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from typing import Any, Optional

from app.database import db_session
from app.services.integrations import (
    dispatch_line_notification,
    get_integration_config,
    log_integration_event,
)
from app.services.pm_engine import evaluate_all_triggers

METADATA_KEYS = {
    "gateway_id", "gw_id", "sn", "gateway_sn", "imei", "client_id",
    "device_id", "dev_id", "dev", "plc_id", "slave_id", "device_address",
    "register_block", "asset_code", "timestamp", "ts", "time", "datetime",
    "status", "online", "msg_id", "seq", "version",
}


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _is_number(val: Any) -> bool:
    if isinstance(val, bool) or val is None:
        return False
    if isinstance(val, (int, float)):
        return True
    if isinstance(val, str):
        try:
            float(val.strip())
            return True
        except ValueError:
            return False
    return False


def _is_truthy_signal(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val > 0
    if isinstance(val, str):
        return val.strip().lower() in ("1", "true", "on", "run", "running", "alarm", "fault", "high", "yes")
    return False


def parse_wideiot_payload(payload: dict, mqtt_topic: str = "") -> tuple[str, str, dict[str, tuple[Any, str]]]:
    """Normalize any WideIOT JSON payload into (gateway_id, device_id, {tag_name: (value, unit)})."""
    gw_id = ""
    for k in ("gateway_id", "gw_id", "sn", "gateway_sn", "imei", "client_id"):
        if payload.get(k) not in (None, ""):
            gw_id = str(payload[k]).strip()
            break

    if not gw_id and mqtt_topic:
        parts = [p for p in mqtt_topic.split("/") if p]
        # e.g. wideiot/gateway/WG783_01/telemetry or wideiot/WG783_01/data
        if len(parts) >= 3 and parts[0].lower() == "wideiot":
            gw_id = parts[2] if parts[1].lower() in ("gateway", "gw", "device") else parts[1]

    dev_id = ""
    for k in ("device_id", "dev_id", "dev", "plc_id", "slave_id", "asset_code"):
        if payload.get(k) not in (None, ""):
            dev_id = str(payload[k]).strip()
            break

    data_node = payload.get("data")
    if not dev_id and isinstance(data_node, dict):
        for k in ("device_id", "dev_id", "device_address", "slave_id"):
            if data_node.get(k) not in (None, ""):
                dev_id = str(data_node[k]).strip()
                break

    tags: dict[str, tuple[Any, str]] = {}

    def _collect_from_list(items: list) -> None:
        for entry in items:
            if not isinstance(entry, dict):
                continue
            tname = entry.get("name") or entry.get("tag") or entry.get("key") or entry.get("id")
            if not tname:
                continue
            val = entry.get("val", entry.get("value", entry.get("v")))
            unit = str(entry.get("unit") or entry.get("uom") or "").strip()
            if val is not None:
                tags[str(tname).strip()] = (val, unit)

    def _collect_from_dict(d: dict) -> None:
        for k, v in d.items():
            if k.lower() in METADATA_KEYS or isinstance(v, (dict, list)):
                continue
            tags[str(k).strip()] = (v, "")

    if isinstance(data_node, dict):
        if isinstance(data_node.get("values"), dict):
            _collect_from_dict(data_node["values"])
        elif isinstance(data_node.get("points"), list):
            _collect_from_list(data_node["points"])
        else:
            _collect_from_dict(data_node)
    elif isinstance(data_node, list):
        _collect_from_list(data_node)

    for list_key in ("points", "tags"):
        if isinstance(payload.get(list_key), list):
            _collect_from_list(payload[list_key])
        elif isinstance(payload.get(list_key), dict):
            _collect_from_dict(payload[list_key])

    for dict_key in ("values", "params"):
        if isinstance(payload.get(dict_key), dict):
            _collect_from_dict(payload[dict_key])

    if not tags:
        _collect_from_dict(payload)

    return gw_id, dev_id, tags


def _resolve_target_assets(
    conn: sqlite3.Connection, gw_id: str, dev_id: str, mqtt_topic: str
) -> list[sqlite3.Row]:
    """Match incoming WideIOT payload to one or more enabled assets."""
    if gw_id and dev_id:
        rows = conn.execute(
            """
            SELECT * FROM assets
            WHERE wideiot_enabled = 1
              AND UPPER(wideiot_gateway_id) = UPPER(?)
              AND UPPER(wideiot_device_id) = UPPER(?)
            """,
            (gw_id, dev_id),
        ).fetchall()
        if rows:
            return rows

    if mqtt_topic:
        rows = conn.execute(
            "SELECT * FROM assets WHERE wideiot_enabled = 1 AND wideiot_topic != '' AND wideiot_topic = ?",
            (mqtt_topic,),
        ).fetchall()
        if rows:
            return rows

    if gw_id:
        rows = conn.execute(
            """
            SELECT * FROM assets
            WHERE wideiot_enabled = 1
              AND UPPER(wideiot_gateway_id) = UPPER(?)
              AND (wideiot_device_id = '' OR UPPER(wideiot_device_id) = UPPER(?))
            """,
            (gw_id, dev_id),
        ).fetchall()
        if rows:
            return rows

    if dev_id:
        rows = conn.execute(
            """
            SELECT * FROM assets
            WHERE wideiot_enabled = 1
              AND (UPPER(wideiot_device_id) = UPPER(?) OR UPPER(asset_code) = UPPER(?))
            """,
            (dev_id, dev_id),
        ).fetchall()
        if rows:
            return rows

    if gw_id:
        rows = conn.execute(
            "SELECT * FROM assets WHERE wideiot_enabled = 1 AND UPPER(asset_code) = UPPER(?)",
            (gw_id,),
        ).fetchall()
        if rows:
            return rows

    return []


def _upsert_meter(conn: sqlite3.Connection, asset_id: int, meter_type: str, reading: float, unit: str, now: str) -> int:
    existing = conn.execute(
        "SELECT meter_id, unit FROM asset_meters WHERE asset_id = ? AND LOWER(meter_type) = LOWER(?)",
        (asset_id, meter_type),
    ).fetchone()
    if existing:
        use_unit = unit or existing["unit"] or "val"
        conn.execute(
            "UPDATE asset_meters SET current_reading = ?, unit = ?, updated_at = ? WHERE meter_id = ?",
            (reading, use_unit, now, existing["meter_id"]),
        )
        return int(existing["meter_id"])
    cur = conn.execute(
        "INSERT INTO asset_meters (asset_id, meter_type, current_reading, unit, updated_at) VALUES (?, ?, ?, ?, ?)",
        (asset_id, meter_type, reading, unit or "val", now),
    )
    return int(cur.lastrowid)


def ingest_wideiot_payload(
    conn: sqlite3.Connection,
    payload: dict,
    mqtt_topic: str = "",
    source: str = "WideIOT-Webhook",
) -> dict:
    """Process an incoming WideIOT gateway payload, update meters & statuses, and evaluate PM/PdM triggers."""
    now = _now()
    gw_id, dev_id, tags = parse_wideiot_payload(payload, mqtt_topic=mqtt_topic)
    matched_assets = _resolve_target_assets(conn, gw_id, dev_id, mqtt_topic)

    if not matched_assets:
        summary = f"Unmatched WideIOT payload (gateway_id='{gw_id}', device_id='{dev_id}', topic='{mqtt_topic}')"
        log_integration_event(conn, "WideIOT", "wideiot.unmatched", "Failed", payload, summary)
        return {
            "matched": False,
            "gateway_id": gw_id,
            "device_id": dev_id,
            "detail": summary,
            "assets_updated": [],
            "triggered_work_orders": [],
        }

    raw_json = json.dumps(payload, ensure_ascii=False)[:4000]
    assets_updated: list[dict] = []
    all_triggered_wos: list[dict] = []

    for asset in matched_assets:
        aid = int(asset["asset_id"])
        try:
            tmap = json.loads(asset["wideiot_tag_map"] or "{}")
        except json.JSONDecodeError:
            tmap = {}

        running_tag = (tmap.get("running_tag") or "").strip()
        alarm_tag = (tmap.get("alarm_tag") or "").strip()
        auto_discover = bool(tmap.get("auto_discover", True))
        explicit_meters = tmap.get("meters") if isinstance(tmap.get("meters"), list) else []

        mapped_tags_lower: set[str] = set()
        if running_tag:
            mapped_tags_lower.add(running_tag.lower())
        if alarm_tag:
            mapped_tags_lower.add(alarm_tag.lower())

        updated_meters: list[dict] = []
        tags_ci = {k.lower(): (k, v[0], v[1]) for k, v in tags.items()}

        # 1. Explicit PLC Tag -> Asset Meter mappings
        for rule in explicit_meters:
            if not isinstance(rule, dict):
                continue
            src_tag = (rule.get("tag") or "").strip()
            m_type = (rule.get("meter_type") or src_tag).strip()
            m_unit = (rule.get("unit") or "").strip()
            if not src_tag or src_tag.lower() not in tags_ci:
                continue
            mapped_tags_lower.add(src_tag.lower())
            _, raw_val, hint_unit = tags_ci[src_tag.lower()]
            if _is_number(raw_val):
                num_val = round(float(raw_val), 4)
                _upsert_meter(conn, aid, m_type, num_val, m_unit or hint_unit, now)
                updated_meters.append({"meter_type": m_type, "value": num_val, "unit": m_unit or hint_unit})

        # 2. Auto-discover remaining numeric tags as Asset Meters
        if auto_discover:
            for k_low, (orig_key, raw_val, hint_unit) in tags_ci.items():
                if k_low in mapped_tags_lower:
                    continue
                if _is_number(raw_val):
                    num_val = round(float(raw_val), 4)
                    _upsert_meter(conn, aid, orig_key, num_val, hint_unit, now)
                    updated_meters.append({"meter_type": orig_key, "value": num_val, "unit": hint_unit or "val"})

        # 3. Alarm / Running state tag evaluation
        new_status = asset["status"]
        if asset["status"] != "Decommissioned":
            if alarm_tag and alarm_tag.lower() in tags_ci and _is_truthy_signal(tags_ci[alarm_tag.lower()][1]):
                new_status = "Breakdown"
                if asset["status"] != "Breakdown":
                    dispatch_line_notification(
                        conn,
                        "wideiot.alarm",
                        f"[WideIOT ALARM] {asset['asset_code']} ({asset['name']}): Tag '{alarm_tag}' triggered Breakdown!",
                        {"asset_code": asset["asset_code"], "gateway_id": gw_id},
                    )
            elif running_tag and running_tag.lower() in tags_ci:
                is_run = _is_truthy_signal(tags_ci[running_tag.lower()][1])
                if is_run and asset["status"] in ("Running", "Warning"):
                    new_status = "Running"

        # 4. Evaluate Meter-based PM & Condition-based PdM schedules
        triggered = evaluate_all_triggers(conn, asset_id=aid)
        all_triggered_wos.extend(triggered)
        if any(w["wo_type"] == "PdM" for w in triggered) and new_status == "Running":
            new_status = "Warning"

        conn.execute(
            """
            UPDATE assets
            SET status = ?, wideiot_last_seen = ?, wideiot_last_payload = ?, updated_at = ?
            WHERE asset_id = ?
            """,
            (new_status, now, raw_json, now, aid),
        )
        assets_updated.append({
            "asset_id": aid,
            "asset_code": asset["asset_code"],
            "status": new_status,
            "meters_updated": updated_meters,
        })

    summary = (
        f"[{source}] GW={gw_id or '-'} DEV={dev_id or '-'} -> "
        f"Updated {', '.join(a['asset_code'] for a in assets_updated)} "
        f"(Triggered WOs: {len(all_triggered_wos)})"
    )
    log_integration_event(conn, "WideIOT", "wideiot.telemetry", "Success", payload, summary)
    return {
        "matched": True,
        "gateway_id": gw_id,
        "device_id": dev_id,
        "assets_updated": assets_updated,
        "triggered_work_orders": all_triggered_wos,
    }


class WideIoTMQTTWorker:
    """Background MQTT subscriber connecting FastAPI directly to a WideIOT MQTT broker."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._client: Any = None
        self.enabled: bool = False
        self.connected: bool = False
        self.broker: str = ""
        self.topic: str = ""
        self.messages_received: int = 0
        self.last_message_at: str = ""
        self.last_error: str = ""

    def stop(self) -> None:
        with self._lock:
            if self._client is not None:
                try:
                    self._client.loop_stop()
                    self._client.disconnect()
                except Exception:
                    pass
                self._client = None
            self.connected = False

    def reload_from_db(self) -> dict:
        """Start, reconnect, or stop the background MQTT subscriber based on integration_configs."""
        self.stop()
        with db_session() as conn:
            enabled, cfg = get_integration_config(conn, "iot_mqtt")

        self.enabled = enabled
        host = (cfg.get("broker_host") or "").strip()
        port = int(cfg.get("broker_port") or 1883)
        topic = (cfg.get("topic_pattern") or "wideiot/#").strip()
        username = (cfg.get("username") or "").strip()
        password = cfg.get("password") or ""

        self.broker = f"{host}:{port}" if host else ""
        self.topic = topic

        if not enabled or not host:
            self.last_error = ""
            return self.get_status()

        try:
            import paho.mqtt.client as mqtt

            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
            if username:
                client.username_pw_set(username, password)

            def on_connect(c, _ud, _fl, rc, _props=None):
                if rc == 0:
                    self.connected = True
                    self.last_error = ""
                    c.subscribe(topic)
                else:
                    self.connected = False
                    self.last_error = f"MQTT connect rc={rc}"

            def on_disconnect(_c, _ud, _fl, rc, _props=None):
                self.connected = False
                if rc != 0:
                    self.last_error = f"Disconnected (rc={rc})"

            def on_message(_c, _ud, msg):
                try:
                    data = json.loads(msg.payload.decode("utf-8"))
                    if isinstance(data, dict):
                        with db_session() as s_conn:
                            ingest_wideiot_payload(s_conn, data, mqtt_topic=msg.topic, source=f"MQTT:{msg.topic}")
                        self.messages_received += 1
                        self.last_message_at = _now()
                except Exception as exc:
                    self.last_error = f"Payload error on {msg.topic}: {exc}"

            client.on_connect = on_connect
            client.on_disconnect = on_disconnect
            client.on_message = on_message
            client.connect_async(host, port, keepalive=60)
            client.loop_start()
            with self._lock:
                self._client = client
        except Exception as exc:
            self.last_error = str(exc)
            self.connected = False

        return self.get_status()

    def get_status(self) -> dict:
        return {
            "enabled": self.enabled,
            "connected": self.connected,
            "broker": self.broker,
            "topic": self.topic,
            "messages_received": self.messages_received,
            "last_message_at": self.last_message_at,
            "last_error": self.last_error,
        }


mqtt_worker = WideIoTMQTTWorker()
