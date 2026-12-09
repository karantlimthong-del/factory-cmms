"""WideIOT / PLC MQTT-to-CMMS Bridge Script (paho-mqtt + httpx).

Use this standalone bridge when your WideIOT Gateway publishes to a factory-local
LAN MQTT broker (e.g. 192.168.1.10:1883) while your CMMS runs on Railway Cloud
(e.g. https://factory-cmms-production.up.railway.app).

If your WideIOT Gateway connects directly to a Cloud MQTT Broker (EMQX / HiveMQ)
or uses HTTP POST Webhook, you do not even need this script — configure it directly
inside FactoryCore CMMS (Module 1 Asset + Module 7 WideIOT Gateway).
"""

from __future__ import annotations

import json
import os
import sys
from urllib.parse import quote

import httpx
import paho.mqtt.client as mqtt

CMMS_API_URL = os.environ.get("CMMS_API_URL", "https://factory-cmms-production.up.railway.app").rstrip("/")
GATEWAY_TOKEN = os.environ.get("WIDEIOT_GATEWAY_TOKEN", "")
MQTT_BROKER = os.environ.get("MQTT_BROKER", "127.0.0.1")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
MQTT_USER = os.environ.get("MQTT_USER", "")
MQTT_PASSWORD = os.environ.get("MQTT_PASSWORD", "")
MQTT_TOPIC = os.environ.get("MQTT_TOPIC", "wideiot/#")


def on_connect(client, _userdata, _flags, reason_code, _properties=None):
    print(f"[WideIOT Bridge] Connected to {MQTT_BROKER}:{MQTT_PORT} (rc={reason_code})")
    client.subscribe(MQTT_TOPIC)
    print(f"[WideIOT Bridge] Subscribed to topic: {MQTT_TOPIC}")


def on_message(_client, _userdata, msg):
    try:
        data = json.loads(msg.payload.decode("utf-8"))
        headers = {"Content-Type": "application/json"}
        if GATEWAY_TOKEN:
            headers["X-Gateway-Token"] = GATEWAY_TOKEN
        url = f"{CMMS_API_URL}/api/integrations/wideiot/webhook?topic={quote(msg.topic)}"
        resp = httpx.post(url, headers=headers, json=data, timeout=8.0)
        print(f"[WideIOT Bridge] {msg.topic} -> HTTP {resp.status_code}: {resp.text[:180]}")
    except Exception as exc:
        print(f"[WideIOT Bridge] Error handling message on {msg.topic}: {exc}", file=sys.stderr)


def main():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if MQTT_USER:
        client.username_pw_set(MQTT_USER, MQTT_PASSWORD)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
    client.loop_forever()


if __name__ == "__main__":
    main()
