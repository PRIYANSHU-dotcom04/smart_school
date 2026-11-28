import asyncio
import json
from datetime import datetime, timezone
from typing import Dict, Set
import paho.mqtt.client as mqtt
from fastapi import WebSocket

device_status_store: Dict[str, dict] = {}
websocket_clients: Set[WebSocket] = set()

MQTT_HOST = "13.50.238.160"
MQTT_PORT = 1883
MQTT_USER = "mqttuser"
MQTT_PASSWORD = "suryaiot1"


def on_mqtt_message(client, userdata, msg):
    try:
        print("RAW:", msg.topic, msg.payload.decode())   # Debug ke liye

        data = json.loads(msg.payload.decode("utf-8"))
        device_id = data.get("device_id")
        if not device_id:
            return

        device_info = {
            "device_id": device_id,
            "hardware_id": data.get("hardware_id"),
            "room_id": data.get("room_id"),
            "status": data.get("status", "UNKNOWN"),
            "online": True,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }

        device_status_store[device_id] = device_info

        # Live update bhejo
        asyncio.create_task(broadcast_status(device_info))
        print(f"Updated: {device_id} → {device_info['status']}")

    except Exception as e:
        print("MQTT Error:", e)


async def broadcast_status(data: dict):
    """Live update: single device"""
    message = {
        "type": "update",
        "device": data
    }
    dead = set()
    for ws in list(websocket_clients):
        try:
            await ws.send_json(message)
        except Exception:
            dead.add(ws)
    websocket_clients.difference_update(dead)


def start_mqtt_listener():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="fastapi-multi-listener")
    client.username_pw_set(MQTT_USER, MQTT_PASSWORD)
    client.on_message = on_mqtt_message

    try:
        client.connect(MQTT_HOST, MQTT_PORT, 60)
        client.subscribe("smartschool/+/+/+/+/status")
        client.loop_start()
        print("MQTT multi-device listener started")
    except Exception as e:
        print("MQTT Connection Failed:", e)