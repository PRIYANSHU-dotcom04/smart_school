from fastapi import HTTPException
from datetime import datetime, UTC
import db
import id_generate

id_generate = id_generate.generate_id
floor_collection = db.Floor_collection

def create_floor(floor_data):
    floor_dict = floor_data.model_dump()
    floor_dict["floor_id"] = id_generate()
    floor_dict["created_at"] = datetime.now(UTC)
    floor_collection.insert_one(floor_dict)

    building_id = floor_dict.get("building_id")
    if building_id:
        total = floor_collection.count_documents({"building_id": building_id})
        db.buildings_collection.update_one(
            {"building_id": building_id},
            {"$set": {"total_floors": total, "updated_at": datetime.now(UTC)}}
        )
    return {"message": "Floor created successfully", "floor_id": floor_dict["floor_id"]}

def get_floor(floor_id: str):
    floor = floor_collection.find_one({"floor_id": floor_id}, {"_id": 0})
    if not floor:
        raise HTTPException(status_code=404, detail="Floor not found")
    return floor

def get_all_floors():
    floors = list(floor_collection.find({}, {"_id": 0}))
    if not floors:
        raise HTTPException(status_code=404, detail="No floors found")
    return floors

def update_floor(floor_id: str, floor_data):
    floor_dict = floor_data.model_dump(exclude_unset=True)
    floor_dict["updated_at"] = datetime.now(UTC)
    result = floor_collection.update_one({"floor_id": floor_id}, {"$set": floor_dict})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Floor not found")
    return {"message": "Floor updated successfully"}

def delete_floor(floor_id: str):
    floor = floor_collection.find_one({"floor_id": floor_id})
    if not floor:
        raise HTTPException(status_code=404, detail="Floor not found")

    building_id = floor.get("building_id")
    result = floor_collection.delete_one({"floor_id": floor_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Floor not found")

    if building_id:
        total = floor_collection.count_documents({"building_id": building_id})
        db.buildings_collection.update_one(
            {"building_id": building_id},
            {"$set": {"total_floors": total, "updated_at": datetime.now(UTC)}}
        )
    return {"message": "Floor deleted successfully"}