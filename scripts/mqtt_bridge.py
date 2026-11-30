"""Optional IIoT MQTT-to-CMMS Bridge Script (uses paho-mqtt + httpx).

Subscribes to factory telemetry topics (e.g. `factory/CNC-001-SPDL/telemetry`)
and forwards sensor readings to Module 7 `/api/integrations/iot/telemetry`
to update `asset_meters` and trigger Meter-based / Condition-based (PdM) Work Orders.

Expected MQTT JSON payload example:
    {"asset_code": "CNC-001-SPDL", "meter_type": "Vibration", "value": 5.2, "unit": "mm/s"}
"""

from __future__ import annotations

import json
import os
import sys

import httpx
import paho.mqtt.client as mqtt

CMMS_API_URL = os.environ.get("CMMS_API_URL", "http://127.0.0.1:8000")
MQTT_BROKER = os.environ.get("MQTT_BROKER", "127.0.0.1")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
MQTT_TOPIC = os.environ.get("MQTT_TOPIC", "factory/+/telemetry")


def on_connect(client, _userdata, _flags, reason_code, _properties=None):
    print(f"[MQTT Bridge] Connected to {MQTT_BROKER}:{MQTT_PORT} (rc={reason_code})")
    client.subscribe(MQTT_TOPIC)
    print(f"[MQTT Bridge] Subscribed to topic: {MQTT_TOPIC}")


def on_message(_client, _userdata, msg):
    try:
        data = json.loads(msg.payload.decode("utf-8"))
        data.setdefault("source", f"MQTT:{msg.topic}")
        resp = httpx.post(f"{CMMS_API_URL}/api/integrations/iot/telemetry", json=data, timeout=5.0)
        print(f"[MQTT Bridge] {msg.topic} -> HTTP {resp.status_code}: {resp.text[:160]}")
    except Exception as exc:
        print(f"[MQTT Bridge] Error handling message on {msg.topic}: {exc}", file=sys.stderr)


def main():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
    client.loop_forever()


if __name__ == "__main__":
    main()
