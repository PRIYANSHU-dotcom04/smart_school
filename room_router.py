from fastapi import HTTPException
from datetime import datetime, UTC
import db
import id_generate

id_generate = id_generate.generate_id
rooms_collection = db.room_collection

def create_room(room_data):
    room_dict = room_data.model_dump()
    room_dict["room_id"] = id_generate()
    room_dict["created_at"] = datetime.now(UTC)
    rooms_collection.insert_one(room_dict)

    floor_id = room_dict.get("floor_id")
    if floor_id:
        total_rooms = rooms_collection.count_documents({"floor_id": floor_id})
        db.Floor_collection.update_one(
            {"floor_id": floor_id},
            {"$set": {"total_rooms": total_rooms, "updated_at": datetime.now(UTC)}}
        )
    return {"message": "Room created successfully", "room_id": room_dict["room_id"]}

def get_room(room_id: str):
    room = rooms_collection.find_one({"room_id": room_id}, {"_id": 0})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    return room

def get_all_rooms():
    rooms = list(rooms_collection.find({}, {"_id": 0}))
    if not rooms:
        raise HTTPException(status_code=404, detail="No rooms found")
    return rooms

def update_room(room_id: str, room_data):
    room_dict = room_data.model_dump(exclude_unset=True)
    room_dict["updated_at"] = datetime.now(UTC)
    result = rooms_collection.update_one({"room_id": room_id}, {"$set": room_dict})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Room not found")
    return {"message": "Room updated successfully"}

def delete_room(room_id: str):
    room = rooms_collection.find_one({"room_id": room_id})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")

    floor_id = room.get("floor_id")
    result = rooms_collection.delete_one({"room_id": room_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Room not found")

    if floor_id:
        total_rooms = rooms_collection.count_documents({"floor_id": floor_id})
        db.Floor_collection.update_one(
            {"floor_id": floor_id},
            {"$set": {"total_rooms": total_rooms, "updated_at": datetime.now(UTC)}}
        )
    return {"message": "Room deleted successfully"}

