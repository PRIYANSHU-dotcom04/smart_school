from pydantic import BaseModel
from typing import Optional, Literal

class Building(BaseModel):
    building_name: str
    total_floors: Optional[int] = 0
    status: Literal["Active", "Deactive"] = "Active"
    address: Optional[str] = None

class UpdateBuilding(BaseModel):
    building_name: Optional[str] = None
    total_floors: Optional[int] = None
    status: Optional[Literal["Active", "Deactive"]] = None
    address: Optional[str] = None

class Floor(BaseModel):
    building_id: str
    floor_number: int
    status: Literal["Active", "Deactive"] = "Active"
    total_rooms: Optional[int] = 0

class UpdateFloor(BaseModel):
    floor_number: Optional[int] = None
    status: Optional[Literal["Active", "Deactive"]] = None
    total_rooms: Optional[int] = None

class Room(BaseModel):
    building_id: str
    floor_id: str
    room_name: str
    room_type: Literal["Classroom", "Laboratory", "Library", "Office", "Auditorium"]
    total_lights: Optional[int] = 0
    total_fans: Optional[int] = 0
    status: Literal["Active", "Deactive"] = "Active"

class UpdateRoom(BaseModel):
    room_name: Optional[str] = None
    room_type: Optional[Literal["Classroom", "Laboratory", "Library", "Office", "Auditorium"]] = None
    total_lights: Optional[int] = None
    total_fans: Optional[int] = None
    status: Optional[Literal["Active", "Deactive"]] = None

class Device(BaseModel):
    hardware_id: Optional[str] = None
    room_id: str
    building_id: Optional[str] = "B001"
    floor_id: Optional[str] = "F01"
    device_name: str
    device_type: Literal["Light", "Fan"]
    power_w: int
    control_mode: Literal["MANUAL", "AUTOMATIC"] = "MANUAL"
    online: bool = True

class DeviceStatus(BaseModel):
    status: Literal["ON", "OFF", "on", "off", "On", "Off"]