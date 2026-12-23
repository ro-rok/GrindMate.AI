"""
Limits kept in MongoDB. A request is reserved in one atomic update before the model is called, so
two requests cannot both take the last slot; the estimate is corrected afterwards.
"""
from datetime import datetime, time, timedelta, timezone

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from ..config import get_settings
from ..core.clock import utcnow, zone
from ..core.errors import AppError


def local_day(tz: str | None) -> tuple[str, datetime]:
    """The learner's date and when it ends."""
    now = utcnow().astimezone(zone(tz))
    reset = datetime.combine(now.date() + timedelta(days=1), time.min, tzinfo=now.tzinfo)
    return now.date().isoformat(), reset.astimezone(timezone.utc)


async def _take(collection, key: dict, limits: tuple[int, int], tokens: int, expires: datetime) -> bool:
    max_requests, max_tokens = limits
    if tokens > max_tokens or max_requests < 1:
        return False
    query = {**key, "requests_made": {"$lt": max_requests}, "tokens_used": {"$lte": max_tokens - tokens}}
    update = {"$inc": {"requests_made": 1, "tokens_used": tokens}, "$setOnInsert": {"expires_at": expires}}
    for _ in range(2):
        try:
            return await collection.find_one_and_update(query, update, upsert=True, return_document=ReturnDocument.AFTER) is not None
        except DuplicateKeyError:
            # The row exists and the condition failed (limit reached), or two first requests raced.
            continue
    return False


class Reservation:
    def __init__(self, db, keys: list[tuple[str, dict]], tokens: int):
        self.db, self.keys, self.tokens, self.closed = db, keys, tokens, False

    async def settle(self, actual_tokens: int) -> None:
        await self._adjust(0, actual_tokens - self.tokens)

    async def release(self) -> None:
        """The provider did no work, so nothing is charged."""
        await self._adjust(-1, -self.tokens)

    async def _adjust(self, requests: int, tokens: int) -> None:
        if self.closed:
            return
        self.closed = True
        for name, key in self.keys:
            await self.db[name].update_one(key, {"$inc": {"requests_made": requests, "tokens_used": tokens}})


async def reserve_free(db, user_id: str, tz: str, model_id: str, tokens: int) -> Reservation:
    s = get_settings()
    day, reset = local_day(tz)
    mine = {"user_id": ObjectId(user_id), "date": day}
    if not await _take(db["rate_limits"], mine, (s.free_requests_per_day, s.free_tokens_per_day), tokens, reset + timedelta(days=2)):
        raise AppError(429, "You have used today’s free tutor requests. Add your own key in Settings, or come back tomorrow.",
                       code="user_quota", headers={"Retry-After": str(int((reset - utcnow()).total_seconds()))},
                       extra={"reset_time_unix": int(reset.timestamp())})
    reservation = Reservation(db, [("rate_limits", mine)], tokens)
    today = utcnow().date().isoformat()
    shared = {"key": f"{model_id}:{today}"}
    if not await _take(db["llm_global"], shared, (s.global_free_requests_per_day, s.global_free_tokens_per_day), tokens, utcnow() + timedelta(days=2)):
        await reservation.release()
        raise AppError(429, "The shared free tier is used up for today. Add your own key in Settings, or try another free model.", code="shared_quota")
    reservation.keys.append(("llm_global", shared))
    return reservation


async def budget(db, user_id: str, tz: str) -> dict:
    s = get_settings()
    day, reset = local_day(tz)
    row = await db["rate_limits"].find_one({"user_id": ObjectId(user_id), "date": day}) or {}
    return {"requests_remaining": max(0, s.free_requests_per_day - row.get("requests_made", 0)),
            "tokens_remaining": max(0, s.free_tokens_per_day - row.get("tokens_used", 0)),
            "request_limit": s.free_requests_per_day, "token_limit": s.free_tokens_per_day,
            "reset_at": reset.isoformat(), "reset_time_unix": int(reset.timestamp())}


class concurrency_slot:
    """
    At most N model calls in flight per learner, and never the same one twice (a double click
    or a second tab). A slot left by a crash expires.
    """

    def __init__(self, db, user_id: str, fingerprint: str):
        self.db, self.user_id, self.fingerprint, self.slot = db, ObjectId(user_id), fingerprint, None

    async def __aenter__(self):
        now = utcnow()
        await self.db["llm_inflight"].delete_many({"user_id": self.user_id, "expires_at": {"$lt": now}})
        for slot in range(get_settings().max_concurrent_requests_per_user):
            try:
                await self.db["llm_inflight"].insert_one({"user_id": self.user_id, "slot": slot, "fingerprint": self.fingerprint,
                                                          "expires_at": now + timedelta(minutes=3)})
                self.slot = slot
                return self
            except DuplicateKeyError:
                continue
        raise AppError(429, "Another reply is still being written. Wait for it to finish.", code="busy", headers={"Retry-After": "5"})

    async def __aexit__(self, *_):
        await self.db["llm_inflight"].delete_one({"user_id": self.user_id, "slot": self.slot})
