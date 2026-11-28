import time
from datetime import datetime, timezone
import paho.mqtt.client as mqtt
from pymongo import MongoClient

# ---------- MongoDB ----------
client_mongo = MongoClient("mongodb://localhost:27017/")
db = client_mongo["Smart_School"]
device_status_collection = db["device_status"]

# ---------- MQTT ----------
MQTT_HOST = "13.50.238.160"
MQTT_PORT = 1883
MQTT_USER = "mqttuser"
MQTT_PASSWORD = "suryaiot1"

TOPICS = [
    ("suryaiot2light/status", 0),
    ("suryaiot2fan/status", 0),
    ("suryaiot2pir/status", 0),
]

last_message_time = time.time()
TIMEOUT_SECONDS = 15


def on_connect(client, userdata, flags, reason_code, properties):
    global last_message_time
    if reason_code == 0:
        print("✅ MQTT Connected")
        client.subscribe(TOPICS)
        print("Subscribed to status topics")
        last_message_time = time.time()
    else:
        print("❌ MQTT Connection failed:", reason_code)


def on_message(client, userdata, msg):
    global last_message_time
    try:
        topic = msg.topic
        payload = msg.payload.decode("utf-8").strip()
        now = datetime.now(timezone.utc)
        last_message_time = time.time()

        # ---------- Logic for both Light and Fan ----------
        display_status = payload

        if "light" in topic or "fan" in topic:
            if "ON" in payload.upper():
                display_status = "Motion"
            elif "OFF" in payload.upper():
                display_status = "Non Motion"
        elif "pir" in topic:
            display_status = payload

        print(f"[{now.strftime('%H:%M:%S')}] {topic} → {display_status}")

        # MongoDB save
        if "light" in topic:
            device_type = "Light"
        elif "fan" in topic:
            device_type = "Fan"
        elif "pir" in topic:
            device_type = "PIR"
        else:
            return

        device_status_collection.update_one(
            {"device_type": device_type},
            {"$set": {
                "device_type": device_type,
                "status": display_status,
                "original_status": payload,
                "last_seen": now,
                "topic": topic,
                "online": True
            }},
            upsert=True
        )

    except Exception as e:
        print("Error:", e)


def on_disconnect(client, userdata, flags, reason_code, properties):
    print("❌ MQTT Disconnected!")


# ---------- Start ----------
print("Starting MQTT Status Listener...")
mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="status-listener")
mqtt_client.username_pw_set(MQTT_USER, MQTT_PASSWORD)
mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message
mqtt_client.on_disconnect = on_disconnect

mqtt_client.connect(MQTT_HOST, MQTT_PORT, 60)
mqtt_client.loop_start()

# ---------- Timeout Check ----------
try:
    while True:
        time.sleep(5)
        if time.time() - last_message_time > TIMEOUT_SECONDS:
            print(f"⚠️  Not Working (No status for {TIMEOUT_SECONDS} seconds)")
            device_status_collection.update_many(
                {},
                {"$set": {"online": False, "status": "Not Working"}}
            )
except KeyboardInterrupt:
    print("\nStopping listener...")
    mqtt_client.loop_stop()
    mqtt_client.disconnect()