from fastapi import HTTPException
from datetime import datetime, UTC
import db
import id_generate
import paho.mqtt.client as mqtt

id_generate = id_generate.generate_id
device_collection = db.device_collection
device_status_collection = db.device_status_collection

MQTT_HOST = "13.50.238.160"
MQTT_PORT = 1883
MQTT_USER = "mqttuser"
MQTT_PASSWORD = "suryaiot1"


def get_cmd_topic(device: dict) -> str:
    """Real building_id, floor_id, room_id se topic banata hai"""
    device_id = device.get("device_id")
    if not device_id:
        raise HTTPException(status_code=400, detail="device_id missing")

    room_id = device.get("room_id")
    building_id = device.get("building_id")
    floor_id = device.get("floor_id")

    # Agar device document mein building_id / floor_id nahi hai to Room se nikaalo
    if room_id and (not building_id or not floor_id):
        room = db.room_collection.find_one({"room_id": room_id}, {"_id": 0})
        if room:
            building_id = building_id or room.get("building_id")
            floor_id = floor_id or room.get("floor_id")

    # Fallback
    building_id = building_id or "UNKNOWN"
    floor_id = floor_id or "UNKNOWN"
    room_id = room_id or "UNKNOWN"

    return f"smartschool/{building_id}/{floor_id}/{room_id}/{device_id}/cmd"


def publish_mqtt(topic: str, message: str) -> bool:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="fastapi-publisher")
    client.username_pw_set(MQTT_USER, MQTT_PASSWORD)
    try:
        client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
        client.loop_start()
        result = client.publish(topic, message, qos=0)
        result.wait_for_publish(timeout=5)
        client.loop_stop()
        client.disconnect()
        return True
    except Exception as e:
        print(f"MQTT Publish Error: {e}")
        return False


def create_device(device_data):
    device_dict = device_data.model_dump()
    device_dict["device_id"] = id_generate()
    device_dict["created_at"] = datetime.now(UTC)

    # Real building_id aur floor_id save karo (Room se)
    room_id = device_dict.get("room_id")
    if room_id:
        room = db.room_collection.find_one({"room_id": room_id}, {"_id": 0})
        if room:
            device_dict["building_id"] = room.get("building_id")
            device_dict["floor_id"] = room.get("floor_id")

    device_collection.insert_one(device_dict)
    device_id = device_dict["device_id"]

    # Room counts update
    device_type = device_dict.get("device_type")
    if room_id and device_type:
        if device_type == "Light":
            total = device_collection.count_documents({"room_id": room_id, "device_type": "Light"})
            db.room_collection.update_one(
                {"room_id": room_id},
                {"$set": {"total_lights": total, "updated_at": datetime.now(UTC)}}
            )
        elif device_type == "Fan":
            total = device_collection.count_documents({"room_id": room_id, "device_type": "Fan"})
            db.room_collection.update_one(
                {"room_id": room_id},
                {"$set": {"total_fans": total, "updated_at": datetime.now(UTC)}}
            )

    return {"message": "Device created successfully", "device_id": device_id}


def control_device(device_id: str, status: str):
    status = status.strip().upper()
    if status not in ["ON", "OFF"]:
        raise HTTPException(status_code=400, detail="Status must be ON or OFF")

    device = device_collection.find_one({"device_id": device_id}, {"_id": 0})
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    # MongoDB update
    device_status_collection.update_one(
        {"device_id": device_id},
        {"$set": {
            "device_id": device_id,
            "status": status,
            "device_type": device.get("device_type"),
            "room_id": device.get("room_id"),
            "updated_at": datetime.now(UTC)
        }},
        upsert=True
    )

    device_collection.update_one(
        {"device_id": device_id},
        {"$set": {"status": status, "updated_at": datetime.now(UTC)}}
    )

    # Real topic pe publish
    topic = get_cmd_topic(device)
    mqtt_published = publish_mqtt(topic, status)

    return {
        "message": f"Device set to {status}",
        "device_id": device_id,
        "status": status,
        "mqtt_topic": topic,
        "mqtt_message_sent": status,
        "mqtt_published": mqtt_published
    }


def get_devices(device_id: str):
    device = device_collection.find_one({"device_id": device_id}, {"_id": 0})
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    return device


def get_all_devices():
    devices = list(device_collection.find({}, {"_id": 0}))
    if not devices:
        raise HTTPException(status_code=404, detail="No devices found")
    return devices


def delete_device(device_id: str):
    device = device_collection.find_one({"device_id": device_id})
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    room_id = device.get("room_id")
    device_type = device.get("device_type")

    result = device_collection.delete_one({"device_id": device_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Device not found")

    # Room counts update
    if room_id and device_type:
        if device_type == "Light":
            total = device_collection.count_documents({"room_id": room_id, "device_type": "Light"})
            db.room_collection.update_one(
                {"room_id": room_id},
                {"$set": {"total_lights": total, "updated_at": datetime.now(UTC)}}
            )
        elif device_type == "Fan":
            total = device_collection.count_documents({"room_id": room_id, "device_type": "Fan"})
            db.room_collection.update_one(
                {"room_id": room_id},
                {"$set": {"total_fans": total, "updated_at": datetime.now(UTC)}}
            )

    device_status_collection.delete_one({"device_id": device_id})
    return {"message": "Device deleted successfully"}