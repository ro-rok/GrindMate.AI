from typing import Annotated, Optional

from bson import ObjectId
from fastapi import Depends, HTTPException, Request, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from .config import get_settings
from .core.security import read_access_token
from .db import get_database
from .models.user import UserInDB


async def get_current_user_optional(request: Request, db: AsyncIOMotorDatabase = Depends(get_database)) -> Optional[UserInDB]:
    token = request.cookies.get(get_settings().access_token_cookie_name)
    claims = read_access_token(token) if token else None
    if not claims or not ObjectId.is_valid(claims[0]):
        return None
    doc = await db["users"].find_one({"_id": ObjectId(claims[0])})
    # A password reset bumps token_version, which ends tokens issued before it.
    if not doc or int(doc.get("token_version", 0)) != claims[1]:
        return None
    return UserInDB.from_doc(doc)


async def get_current_user(user: Optional[UserInDB] = Depends(get_current_user_optional)) -> UserInDB:
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    return user


async def get_admin_user(user: UserInDB = Depends(get_current_user)) -> UserInDB:
    """Admin is a role stored in the database (see set_admin.py). No address is special."""
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized")
    return user


CurrentUser = Annotated[UserInDB, Depends(get_current_user)]
OptionalCurrentUser = Annotated[Optional[UserInDB], Depends(get_current_user_optional)]
AdminUser = Annotated[UserInDB, Depends(get_admin_user)]
