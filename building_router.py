from fastapi import HTTPException
from datetime import datetime, UTC
import db
import id_generate

id_generate = id_generate.generate_id
buildings_collection = db.buildings_collection

def create_building(building_data):
    if not building_data:
        raise HTTPException(status_code=400, detail="Invalid building data")
    building_dict = building_data.model_dump()
    building_dict["building_id"] = id_generate()
    building_dict["created_at"] = datetime.now(UTC)
    buildings_collection.insert_one(building_dict)
    return {"message": "Building created successfully", "building_id": building_dict["building_id"]}

def get_building(building_id: str):
    building = buildings_collection.find_one({"building_id": building_id}, {"_id": 0})
    if not building:
        raise HTTPException(status_code=404, detail="Building not found")
    return building

def get_all_buildings():
    buildings = list(buildings_collection.find({}, {"_id": 0}))
    if not buildings:
        raise HTTPException(status_code=404, detail="No buildings found")
    return buildings

def update_building(building_id: str, building_data):
    building_dict = building_data.model_dump(exclude_unset=True)
    building_dict["updated_at"] = datetime.now(UTC)
    result = buildings_collection.update_one({"building_id": building_id}, {"$set": building_dict})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Building not found")
    return {"message": "Building updated successfully"}

def delete_building(building_id: str):
    result = buildings_collection.delete_one({"building_id": building_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Building not found")
    return {"message": "Building deleted successfully"}