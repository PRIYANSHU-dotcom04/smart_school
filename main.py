
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from dotenv import load_dotenv
import os

load_dotenv()

import status_manager
import building_router
import floor_router
import data_models
import room_router
import device_router
import profile_router

app = FastAPI()

# ==================== Profile Image Storage ====================

os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# ==================== Profile Router ====================

app.include_router(profile_router.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup():
    status_manager.start_mqtt_listener()
    profile_router.create_initial_admin()


# ==================== Buildings ====================

@app.post("/buildings", status_code=201, tags=["Buildings"])
def create_new_building(
    building: data_models.Building,
    current_user=Depends(profile_router.require_admin)
):
    return building_router.create_building(building)


@app.get("/buildings/{building_id}", status_code=200, tags=["Buildings"])
def get_building(building_id: str):
    return building_router.get_building(building_id)


@app.get("/buildings", status_code=200, tags=["Buildings"])
def get_all_buildings():
    return building_router.get_all_buildings()


@app.put("/buildings/{building_id}", status_code=200, tags=["Buildings"])
def update_building(
    building_id: str,
    building: data_models.UpdateBuilding,
    current_user=Depends(profile_router.require_admin)
):
    return building_router.update_building(building_id, building)


@app.delete("/buildings/{building_id}", status_code=200, tags=["Buildings"])
def delete_building(
    building_id: str,
    current_user=Depends(profile_router.require_admin)
):
    return building_router.delete_building(building_id)


# ==================== Floors ====================

@app.post("/floors", status_code=201, tags=["Floors"])
def create_new_floor(
    floor: data_models.Floor,
    current_user=Depends(profile_router.require_admin)
):
    return floor_router.create_floor(floor)


@app.get("/floors/{floor_id}", status_code=200, tags=["Floors"])
def get_floor(floor_id: str):
    return floor_router.get_floor(floor_id)


@app.put("/floors/{floor_id}", status_code=200, tags=["Floors"])
def update_floor(
    floor_id: str,
    floor: data_models.UpdateFloor,
    current_user=Depends(profile_router.require_admin)
):
    return floor_router.update_floor(floor_id, floor)


@app.get("/floors", status_code=200, tags=["Floors"])
def get_all_floors():
    return floor_router.get_all_floors()


@app.delete("/floors/{floor_id}", status_code=200, tags=["Floors"])
def delete_floor(
    floor_id: str,
    current_user=Depends(profile_router.require_admin)
):
    return floor_router.delete_floor(floor_id)


# ==================== Rooms ====================

@app.post("/rooms", status_code=201, tags=["Rooms"])
def create_new_room(
    room: data_models.Room,
    current_user=Depends(profile_router.require_admin)
):
    return room_router.create_room(room)


@app.get("/rooms", status_code=200, tags=["Rooms"])
def get_all_rooms():
    return room_router.get_all_rooms()


@app.get("/rooms/{room_id}", status_code=200, tags=["Rooms"])
def get_room(room_id: str):
    return room_router.get_room(room_id)


@app.put("/rooms/{room_id}", status_code=200, tags=["Rooms"])
def update_room(
    room_id: str,
    room: data_models.UpdateRoom,
    current_user=Depends(profile_router.require_admin)
):
    return room_router.update_room(room_id, room)


@app.delete("/rooms/{room_id}", status_code=200, tags=["Rooms"])
def delete_room(
    room_id: str,
    current_user=Depends(profile_router.require_admin)
):
    return room_router.delete_room(room_id)


# ==================== Devices ====================

@app.post("/devices", status_code=201, tags=["Devices"])
def create_device(
    device: data_models.Device,
    current_user=Depends(profile_router.require_admin)
):
    return device_router.create_device(device)


# Both Admin and Member can control devices
@app.put("/devices/{device_id}/status", status_code=200, tags=["Devices"])
def control_device_status(
    device_id: str,
    body: data_models.DeviceStatus
):
    return device_router.control_device(device_id, body.status)


@app.get("/devices/{device_id}", status_code=200, tags=["Devices"])
def get_device(device_id: str):
    return device_router.get_devices(device_id)


@app.get("/devices", status_code=200, tags=["Devices"])
def get_all_devices():
    return device_router.get_all_devices()


@app.delete("/devices/{device_id}", status_code=200, tags=["Devices"])
def delete_device(
    device_id: str,
    current_user=Depends(profile_router.require_admin)
):
    return device_router.delete_device(device_id)


# ==================== Live Status ====================

@app.get("/device-status/", tags=["Live Status"])
def get_live_device_status():
    return {"devices": list(status_manager.device_status_store.values())}


@app.websocket("/ws/device-status")
async def ws_device_status(websocket: WebSocket):
    await websocket.accept()
    status_manager.websocket_clients.add(websocket)

    # Send all devices together
    all_devices = list(status_manager.device_status_store.values())
    await websocket.send_json({"devices": all_devices})

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        status_manager.websocket_clients.discard(websocket)
        