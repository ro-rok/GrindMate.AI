"""The stopwatch for a problem. Time is added up on the server so it survives a reload."""
from bson import ObjectId
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..auth import CurrentUser
from ..catalog import store
from ..core.clock import aware, utcnow
from ..db import get_database
from ..learning import progress

router = APIRouter(prefix="/timer", tags=["timer"])


class TimerRequest(BaseModel):
    question_id: str = Field(max_length=200)


def _state(ref: str, row: dict | None) -> dict:
    row = row or {}
    elapsed, running = row.get("time_spent_seconds", 0), bool(row.get("timer_is_running"))
    started = aware(row.get("timer_started_at")) if running else None
    if started:
        elapsed += progress.clamp_seconds((utcnow() - started).total_seconds())
    return {"question_id": ref, "is_running": running, "elapsed_seconds": elapsed,
            "started_at": started.isoformat() if started else None}


async def _key(db, user, ref: str) -> dict:
    problem = await store.require_problem(db, ref)
    return {"user_id": ObjectId(str(user.id)), "question_id": problem["_id"]}


@router.post("/start")
async def start(body: TimerRequest, current_user: CurrentUser, db=Depends(get_database)):
    key = await _key(db, current_user, body.question_id)
    row = await db["user_questions"].find_one(key)
    if not (row and row.get("timer_is_running")):
        now = utcnow()
        await db["user_questions"].update_one(key, {
            "$set": {"timer_is_running": True, "timer_started_at": now, "last_attempt_at": now, "updated_at": now},
            "$setOnInsert": {"solved": False, "time_spent_seconds": 0, "created_at": now}}, upsert=True)
        await progress.open_attempt(db, current_user.id, key["question_id"])
    return _state(body.question_id, await db["user_questions"].find_one(key))


@router.post("/stop")
async def stop(body: TimerRequest, current_user: CurrentUser, db=Depends(get_database)):
    key = await _key(db, current_user, body.question_id)
    row = await db["user_questions"].find_one(key)
    if row and row.get("timer_is_running"):
        total = _state(body.question_id, row)["elapsed_seconds"]
        # Matching on the start time means two stops cannot both add the same stretch.
        await db["user_questions"].update_one(
            {**key, "timer_started_at": row["timer_started_at"]},
            {"$set": {"timer_is_running": False, "timer_started_at": None, "time_spent_seconds": total, "updated_at": utcnow()}})
        row = await db["user_questions"].find_one(key)
    return _state(body.question_id, row)


@router.post("/reset")
async def reset(body: TimerRequest, current_user: CurrentUser, db=Depends(get_database)):
    key = await _key(db, current_user, body.question_id)
    await db["user_questions"].update_one(
        key, {"$set": {"timer_is_running": False, "timer_started_at": None, "time_spent_seconds": 0, "updated_at": utcnow()}})
    return _state(body.question_id, await db["user_questions"].find_one(key))


@router.get("/{question_id}/state")
async def state(question_id: str, current_user: CurrentUser, db=Depends(get_database)):
    return _state(question_id, await db["user_questions"].find_one(await _key(db, current_user, question_id)))
