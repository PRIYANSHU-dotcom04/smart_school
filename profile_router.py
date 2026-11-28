import os
import uuid
from pathlib import Path
from datetime import datetime, timedelta, timezone

import jwt
from bson import ObjectId
from bson.errors import InvalidId
from pwdlib import PasswordHash

from fastapi import (
    APIRouter,
    HTTPException,
    Depends,
    UploadFile,
    File,
    Form,
)
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from db import users_collection


router = APIRouter()

# ==================== Configuration ====================

SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing from environment variables")

ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = 60 * 24

password_hash = PasswordHash.recommended()
security = HTTPBearer()

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


# ==================== Initial Admin Account ====================

def create_initial_admin():

    username = os.getenv("INITIAL_USERNAME")
    password = os.getenv("INITIAL_PASSWORD")
    name = os.getenv("INITIAL_NAME", "Admin")
    member_id = os.getenv("INITIAL_MEMBER_ID", "S1")

    if not username or not password:
        raise RuntimeError(
            "INITIAL_USERNAME and INITIAL_PASSWORD are required"
        )

    # Check whether the initial Admin already exists.
    existing_user = users_collection.find_one({
        "$or": [
            {"username": username},
            {"member_id": member_id}
        ]
    })

    if existing_user:

        # Give the existing initial account the Admin role.
        users_collection.update_one(
            {"_id": existing_user["_id"]},
            {"$set": {"role": "admin"}}
        )

        print("Initial Admin account already exists.")
        return

    users_collection.insert_one({
        "name": name,
        "member_id": member_id,
        "username": username,
        "password_hash": password_hash.hash(password),
        "role": "admin",
        "profile_image": None,
        "token_version": 0,
        "created_at": datetime.now(timezone.utc)
    })

    print("Initial Admin account created successfully.")


# ==================== Token Creation ====================

def create_access_token(user):

    payload = {
        "sub": str(user["_id"]),
        "token_version": user.get("token_version", 0),
        "exp": datetime.now(timezone.utc) + timedelta(
            minutes=TOKEN_EXPIRE_MINUTES
        )
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


# ==================== Current User Authentication ====================

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = payload.get("sub")
        token_version = payload.get("token_version")

        if not user_id:
            raise HTTPException(
                status_code=401,
                detail="Invalid authentication token"
            )

        try:
            object_id = ObjectId(user_id)
        except InvalidId:
            raise HTTPException(
                status_code=401,
                detail="Invalid authentication token"
            )

        user = users_collection.find_one({"_id": object_id})

        if not user:
            raise HTTPException(
                status_code=401,
                detail="User not found"
            )

        if token_version != user.get("token_version", 0):
            raise HTTPException(
                status_code=401,
                detail="Session expired. Please login again."
            )

        return user

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Login session expired"
        )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication token"
        )


# ==================== Admin Permission ====================

def require_admin(user=Depends(get_current_user)):

    if user.get("role", "member") != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin permission required"
        )

    return user

# ==================== Admin: Create Member ====================

@router.post("/admin/members", tags=["Admin - Members"])
def create_member(
    name: str = Form(...),
    member_id: str = Form(...),
    username: str = Form(...),
    password: str = Form(...),
    admin=Depends(require_admin)
):

    name = name.strip()
    member_id = member_id.strip()
    username = username.strip()

    if not name or not member_id or not username or not password:
        raise HTTPException(
            status_code=400,
            detail="All fields are required"
        )

    if len(password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must contain at least 8 characters"
        )

    # Check duplicate School ID or Username.
    existing_user = users_collection.find_one({
        "$or": [
            {"member_id": member_id},
            {"username": username}
        ]
    })

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="School ID or Username already exists"
        )

    new_member = {
        "name": name,
        "member_id": member_id,
        "username": username,
        "password_hash": password_hash.hash(password),
        "role": "member",
        "profile_image": None,
        "token_version": 0,
        "created_at": datetime.now(timezone.utc)
    }

    result = users_collection.insert_one(new_member)

    return {
        "message": "Member created successfully",
        "member": {
            "id": str(result.inserted_id),
            "name": name,
            "member_id": member_id,
            "username": username,
            "role": "member"
        }
    }


# ==================== Admin: Get All Members ====================

@router.get("/admin/members", tags=["Admin - Members"])
def get_all_members(admin=Depends(require_admin)):

    members = users_collection.find(
        {"role": "member"},
        {
            "password_hash": 0
        }
    ).sort("name", 1)

    return {
        "members": [
            {
                "id": str(member["_id"]),
                "name": member.get("name"),
                "member_id": member.get("member_id"),
                "username": member.get("username"),
                "role": member.get("role"),
                "profile_image": member.get("profile_image"),
                "created_at": member.get("created_at")
            }
            for member in members
        ]
    }


# ==================== Admin: Update Member ====================

@router.put("/admin/members/{user_id}", tags=["Admin - Members"])
def update_member(
    user_id: str,
    name: str | None = Form(None),
    member_id: str | None = Form(None),
    username: str | None = Form(None),
    new_password: str | None = Form(None),
    admin=Depends(require_admin)
):

    try:
        object_id = ObjectId(user_id)
    except InvalidId:
        raise HTTPException(
            status_code=400,
            detail="Invalid Member ID"
        )

    member = users_collection.find_one({"_id": object_id})

    if not member:
        raise HTTPException(
            status_code=404,
            detail="Member not found"
        )

    # Never allow Member management to modify an Admin.
    if member.get("role") != "member":
        raise HTTPException(
            status_code=403,
            detail="Admin account cannot be modified here"
        )

    update_data = {}

    if name is not None:
        name = name.strip()

        if not name:
            raise HTTPException(
                status_code=400,
                detail="Name cannot be empty"
            )

        update_data["name"] = name

    if member_id is not None:
        member_id = member_id.strip()

        if not member_id:
            raise HTTPException(
                status_code=400,
                detail="School ID cannot be empty"
            )

        duplicate = users_collection.find_one({
            "member_id": member_id,
            "_id": {"$ne": object_id}
        })

        if duplicate:
            raise HTTPException(
                status_code=409,
                detail="School ID already exists"
            )

        update_data["member_id"] = member_id

    if username is not None:
        username = username.strip()

        if not username:
            raise HTTPException(
                status_code=400,
                detail="Username cannot be empty"
            )

        duplicate = users_collection.find_one({
            "username": username,
            "_id": {"$ne": object_id}
        })

        if duplicate:
            raise HTTPException(
                status_code=409,
                detail="Username already exists"
            )

        update_data["username"] = username

    if new_password is not None:
        if len(new_password) < 8:
            raise HTTPException(
                status_code=400,
                detail="Password must contain at least 8 characters"
            )

        update_data["password_hash"] = password_hash.hash(new_password)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No changes provided"
        )

    update_operation = {
        "$set": update_data
    }

    # Invalidate existing Member sessions after password reset.
    if "password_hash" in update_data:
        update_operation["$inc"] = {"token_version": 1}

    users_collection.update_one(
        {"_id": object_id},
        update_operation
    )

    updated_member = users_collection.find_one(
        {"_id": object_id},
        {"password_hash": 0}
    )

    return {
        "message": "Member updated successfully",
        "member": {
            "id": str(updated_member["_id"]),
            "name": updated_member.get("name"),
            "member_id": updated_member.get("member_id"),
            "username": updated_member.get("username"),
            "role": updated_member.get("role"),
            "profile_image": updated_member.get("profile_image")
        }
    }


# ==================== Admin: Delete Member ====================

@router.delete("/admin/members/{user_id}", tags=["Admin - Members"])
def delete_member(
    user_id: str,
    admin=Depends(require_admin)
):

    try:
        object_id = ObjectId(user_id)
    except InvalidId:
        raise HTTPException(
            status_code=400,
            detail="Invalid Member ID"
        )

    member = users_collection.find_one({"_id": object_id})

    if not member:
        raise HTTPException(
            status_code=404,
            detail="Member not found"
        )

    # Protect Admin accounts.
    if member.get("role") != "member":
        raise HTTPException(
            status_code=403,
            detail="Admin account cannot be deleted"
        )

    users_collection.delete_one({
        "_id": object_id
    })

    return {
        "message": "Member deleted successfully"
    }
# ==================== Login ====================

# ==================== Login ====================

@router.post("/auth/login", tags=["Authentication"])
def login(
    login_id: str = Form(...),
    password: str = Form(...),
    role: str = Form(...)
):

    role = role.strip().lower()
    login_id = login_id.strip()

    # Validate selected role
    if role not in ["admin", "member"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid account type"
        )

    # 1. Find account using username or member_id
    user = users_collection.find_one({
        "$or": [
            {"username": login_id},
            {"member_id": login_id}
        ]
    })

    # 2. Account does not exist
    if not user:
        raise HTTPException(
            status_code=404,
            detail="Account not found. Please check your username or School ID."
        )

    # 3. Check selected role BEFORE password verification
    actual_role = user.get("role", "member").lower()

    if actual_role != role:
        raise HTTPException(
            status_code=403,
            detail=f"This account belongs to a {actual_role.capitalize()}. Please select {actual_role.capitalize()} login."
        )

    # 4. Verify password
    if not password_hash.verify(
        password,
        user.get("password_hash", "")
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect password. Please try again."
        )

    # 5. Generate JWT token
    token = create_access_token(user)

    return {
        "message": "Login successful",
        "access_token": token,
        "token_type": "bearer",
        "role": actual_role,
        "name": user["name"]
    }


# ==================== Logout ====================

@router.post("/auth/logout", tags=["Authentication"])
def logout(user=Depends(get_current_user)):

    users_collection.update_one(
        {"_id": user["_id"]},
        {"$inc": {"token_version": 1}}
    )

    return {
        "message": "Logged out successfully"
    }


# ==================== Get Profile ====================

@router.get("/users/profile", tags=["User Profile"])
def get_profile(user=Depends(get_current_user)):

    return {
        "name": user["name"],
        "member_id": user.get("member_id"),
        "username": user["username"],
        "role": user.get("role", "member"),
        "profile_image": user.get("profile_image")
    }


# ==================== Update Profile ====================

@router.put("/users/profile", tags=["User Profile"])
def update_profile(
    name: str = Form(...),
    profile_image: UploadFile | None = File(None),
    user=Depends(get_current_user)
):

    name = name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Name cannot be empty"
        )

    update_data = {
        "name": name
    }

    if profile_image:

        allowed_types = {
            "image/jpeg",
            "image/png",
            "image/webp"
        }

        if profile_image.content_type not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail="Only JPG, PNG and WEBP images are allowed"
            )

        image_data = profile_image.file.read()

        if len(image_data) > 5 * 1024 * 1024:
            raise HTTPException(
                status_code=400,
                detail="Image size must be less than 5 MB"
            )

        extension = {
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp"
        }[profile_image.content_type]

        filename = f"{uuid.uuid4().hex}{extension}"
        file_path = UPLOAD_DIR / filename

        with open(file_path, "wb") as image_file:
            image_file.write(image_data)

        update_data["profile_image"] = f"/uploads/{filename}"

    users_collection.update_one(
        {"_id": user["_id"]},
        {"$set": update_data}
    )

    return {
    "message": "Profile updated successfully",
    "name": name,
    "member_id": user.get("member_id"),
    "username": user.get("username"),
    "role": user.get("role", "member"),
    "profile_image": update_data.get(
        "profile_image",
        user.get("profile_image")
        )
    }   

# ==================== Admin: Change Own Credentials ====================

@router.put("/auth/credentials", tags=["Authentication"])
def update_credentials(
    current_password: str = Form(...),
    new_username: str = Form(...),
    new_password: str = Form(...),
    user=Depends(require_admin)
):

    if not password_hash.verify(
        current_password,
        user["password_hash"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Current password is incorrect"
        )

    new_username = new_username.strip()

    if not new_username or not new_password:
        raise HTTPException(
            status_code=400,
            detail="Username and password cannot be empty"
        )

    existing_user = users_collection.find_one({
        "username": new_username,
        "_id": {"$ne": user["_id"]}
    })

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Username already exists"
        )

    users_collection.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "username": new_username,
                "password_hash": password_hash.hash(new_password)
            },
            "$inc": {
                "token_version": 1
            }
        }
    )

    return {
        "message": "Credentials updated. Please login again."
    }