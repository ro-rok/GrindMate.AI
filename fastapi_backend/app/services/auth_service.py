"""Refresh tokens: random, stored hashed, rotated on use. Replaying an old one ends the whole family."""
import secrets
import uuid
from datetime import timedelta

from bson import ObjectId

from ..config import get_settings
from ..core.clock import aware, utcnow
from ..core.security import sha256

# Two tabs can send the same token within moments of each other; that is not theft.
REUSE_GRACE = timedelta(seconds=10)


def new_token() -> str:
    return secrets.token_urlsafe(48)


async def issue_refresh_token(db, user_id: str, family_id: str | None = None) -> str:
    token = new_token()
    now = utcnow()
    await db["refresh_tokens"].insert_one({
        "user_id": ObjectId(user_id), "token_family_id": family_id or str(uuid.uuid4()), "token_hash": sha256(token),
        "expires_at": now + timedelta(days=get_settings().refresh_token_expire_days), "created_at": now,
        "revoked": False, "revoked_at": None,
    })
    return token


async def rotate_refresh_token(db, token: str) -> tuple[str, str] | None:
    """(user_id, new token), or None when the token cannot be used."""
    now = utcnow()
    # One atomic claim: of two simultaneous requests only one can win.
    doc = await db["refresh_tokens"].find_one_and_update(
        {"token_hash": sha256(token), "revoked": False},
        {"$set": {"revoked": True, "revoked_at": now, "rotated": True}},
    )
    if doc is None:
        old = await db["refresh_tokens"].find_one({"token_hash": sha256(token)})
        if old and old.get("rotated") and now - aware(old["revoked_at"]) > REUSE_GRACE:
            await revoke_family(db, old["token_family_id"])
        return None
    if aware(doc["expires_at"]) < now:
        return None
    user_id = str(doc["user_id"])
    return user_id, await issue_refresh_token(db, user_id, doc["token_family_id"])


async def revoke_family(db, family_id: str) -> None:
    await db["refresh_tokens"].update_many({"token_family_id": family_id, "revoked": False}, {"$set": {"revoked": True, "revoked_at": utcnow()}})


async def revoke_token(db, token: str) -> None:
    doc = await db["refresh_tokens"].find_one({"token_hash": sha256(token)})
    if doc:
        await revoke_family(db, doc["token_family_id"])


async def revoke_all_sessions(db, user_id: ObjectId) -> None:
    await db["refresh_tokens"].update_many({"user_id": user_id}, {"$set": {"revoked": True, "revoked_at": utcnow()}})
    await db["users"].update_one({"_id": user_id}, {"$inc": {"token_version": 1}})
