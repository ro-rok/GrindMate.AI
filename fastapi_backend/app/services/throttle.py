"""Fixed-window counters kept in MongoDB, so limits hold across restarts and workers."""
from datetime import timedelta

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from ..core.clock import utcnow
from ..core.errors import AppError
from ..core.security import sha256


async def hit(db, scope: str, subject: str, limit: int, window_seconds: int) -> None:
    """Count one use and raise 429 once there have been more than `limit` in this window."""
    now = utcnow()
    window = int(now.timestamp()) // window_seconds
    key = f"{scope}:{sha256(subject.lower())[:32]}:{window}"
    update = {"$inc": {"count": 1}, "$setOnInsert": {"expires_at": now + timedelta(seconds=window_seconds * 2)}}
    for _ in range(2):
        try:
            doc = await db["throttles"].find_one_and_update({"key": key}, update, upsert=True, return_document=ReturnDocument.AFTER)
            break
        except DuplicateKeyError:  # two first hits at once; the second try updates
            continue
    if doc["count"] > limit:
        retry = window_seconds - int(now.timestamp()) % window_seconds
        raise AppError(429, "Too many attempts. Wait a while and try again.", code="throttled", headers={"Retry-After": str(retry)})
