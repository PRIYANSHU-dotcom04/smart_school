from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017/")
db = client["Smart_School"]

buildings_collection = db["buildings"]
Floor_collection = db["Floors"]
room_collection = db["Rooms"]
device_collection = db["Devices"]
device_status_collection = db["device_status"]

# User authentication and profile
users_collection = db["users"]


# buildings_collection.delete_many({})
# Floor_collection.delete_many({})
# room_collection.delete_many({})
# device_collection.delete_many({})
# device_status_collection.delete_many({})
# users_collection.delete_many({})