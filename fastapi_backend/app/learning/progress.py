"""
One record per sitting with a problem (an "attempt"), and the single place where a problem is
marked solved. An attempt counts as independent when no hint above level 1 was opened in it.
"""
from datetime import date, timedelta

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from ..core.clock import aware, local_date, utcnow
from . import review

OUTCOMES = ("solved", "stuck", "abandoned")
MAX_SECONDS = 24 * 3600


def clamp_seconds(value) -> int:
    try:
        return max(0, min(int(value or 0), MAX_SECONDS))
    except (TypeError, ValueError, OverflowError):
        return 0


async def event(db, user_id, problem_id: ObjectId, kind: str, data: dict | None = None, attempt_id=None) -> dict:
    """The timeline a replay is built from. Only what actually happened goes in."""
    doc = {"user_id": ObjectId(str(user_id)), "question_id": problem_id, "attempt_id": attempt_id, "kind": kind,
           "data": data or {}, "at": utcnow()}
    doc["_id"] = (await db["session_events"].insert_one(doc)).inserted_id
    return doc


async def open_attempt(db, user_id, problem_id: ObjectId) -> dict:
    key = {"user_id": ObjectId(str(user_id)), "question_id": problem_id, "status": "open"}
    fresh = {"started_at": utcnow(), "max_level": 0, "tutor_used": False, "seconds": 0, "retracted": False}
    for _ in range(2):
        try:
            existing = await db["attempts"].find_one(key)
            if existing:
                return existing
            doc = await db["attempts"].find_one_and_update(key, {"$setOnInsert": fresh}, upsert=True, return_document=ReturnDocument.AFTER)
            await event(db, user_id, problem_id, "opened", attempt_id=doc["_id"])
            return doc
        except DuplicateKeyError:
            continue
    return await db["attempts"].find_one(key)


async def note_hint(db, user_id, problem_id: ObjectId, level: int) -> None:
    attempt = await open_attempt(db, user_id, problem_id)
    await db["attempts"].update_one({"_id": attempt["_id"]}, {"$max": {"max_level": level}})
    await event(db, user_id, problem_id, "hint", {"level": level}, attempt["_id"])


async def note_tutor(db, user_id, problem_id: ObjectId, purpose: str) -> None:
    attempt = await open_attempt(db, user_id, problem_id)
    await db["attempts"].update_one({"_id": attempt["_id"]}, {"$set": {"tutor_used": True}})
    await event(db, user_id, problem_id, "tutor", {"purpose": purpose}, attempt["_id"])


def outcome_name(outcome: str, level: int) -> str:
    if outcome != "solved":
        return outcome
    return "solved_independent" if level <= 1 else "solved_assisted"


async def close_attempt(db, user, problem_id: ObjectId, outcome: str, seconds: int = 0, client_key: str | None = None) -> dict:
    """Finishing is idempotent: the same key, or a second click, returns the first result."""
    user_id = ObjectId(str(user.id))
    client_key = str(client_key)[:80] if client_key else None
    if client_key:
        done = await db["attempts"].find_one({"user_id": user_id, "client_key": client_key})
        if done:
            return done
    open_one = await db["attempts"].find_one({"user_id": user_id, "question_id": problem_id, "status": "open"})
    if not open_one:
        recent = await db["attempts"].find_one(
            {"user_id": user_id, "question_id": problem_id, "status": "closed", "retracted": False},
            sort=[("ended_at", -1)])
        if recent and recent.get("result") == outcome and utcnow() - aware(recent["ended_at"]) < timedelta(seconds=60):
            return recent
        open_one = await open_attempt(db, user_id, problem_id)
    level = open_one.get("max_level", 0)
    changes = {"status": "closed", "result": outcome, "outcome": outcome_name(outcome, level), "ended_at": utcnow(),
               "seconds": clamp_seconds(seconds) or open_one.get("seconds", 0)}
    if client_key:
        changes["client_key"] = client_key
    closed = await db["attempts"].find_one_and_update(
        {"_id": open_one["_id"], "status": "open"}, {"$set": changes}, return_document=ReturnDocument.AFTER)
    if not closed:  # another request finished it first
        return await db["attempts"].find_one({"_id": open_one["_id"]})
    await event(db, user_id, problem_id, "finished", {"outcome": closed["outcome"], "seconds": closed["seconds"]}, closed["_id"])
    scheduled = await review.after_attempt(db, user, problem_id, outcome, level)
    await db["attempts"].update_one({"_id": closed["_id"]}, {"$set": {"review_due_on": scheduled["due_on"]}})
    closed["review_due_on"] = scheduled["due_on"]
    return closed


async def mark_solved(db, user, problem: dict, seconds: int = 0, client_key: str | None = None) -> dict:
    user_id, problem_id = ObjectId(str(user.id)), problem["_id"]
    key = {"user_id": user_id, "question_id": problem_id}
    now = utcnow()
    row = await db["user_questions"].find_one(key) or {}
    seconds = clamp_seconds(seconds)
    total = row.get("time_spent_seconds", 0)
    if row.get("timer_is_running") and row.get("timer_started_at"):
        total += clamp_seconds((now - aware(row["timer_started_at"])).total_seconds())
    # The page sends the whole time for the sitting and the timer has been adding up the same
    # minutes, so the larger of the two is kept rather than their sum.
    total = max(total, seconds)
    attempt = await close_attempt(db, user, problem_id, "solved", seconds or total, client_key)
    changes = {"solved": True, "time_spent_seconds": total, "timer_is_running": False, "timer_started_at": None, "updated_at": now}
    if not row.get("solved"):
        changes["solved_at"] = now
    await db["user_questions"].update_one(key, {"$set": changes, "$setOnInsert": {"created_at": now}}, upsert=True)
    return attempt


async def unsolve(db, user, problem: dict) -> None:
    user_id, problem_id = ObjectId(str(user.id)), problem["_id"]
    key = {"user_id": user_id, "question_id": problem_id}
    await db["user_questions"].update_one(key, {"$set": {"solved": False, "updated_at": utcnow()}})
    latest = await db["attempts"].find_one({**key, "status": "closed", "result": "solved", "retracted": False}, sort=[("ended_at", -1)])
    if latest:
        await db["attempts"].update_one({"_id": latest["_id"]}, {"$set": {"retracted": True}})
        await db["review_items"].delete_one(key)


async def solve_days(db, user) -> dict[date, int]:
    """How many different problems were solved on each of the learner's local days."""
    user_id = ObjectId(str(user.id))
    seen: set = set()
    async for row in db["user_questions"].find({"user_id": user_id, "solved": True}, {"question_id": 1, "solved_at": 1}):
        if row.get("solved_at"):
            seen.add((local_date(row["solved_at"], user.timezone), row["question_id"]))
    async for row in db["attempts"].find({"user_id": user_id, "result": "solved", "retracted": False}, {"question_id": 1, "ended_at": 1}):
        seen.add((local_date(row["ended_at"], user.timezone), row["question_id"]))
    days: dict[date, int] = {}
    for day, _ in seen:
        days[day] = days.get(day, 0) + 1
    return days


async def streak(db, user) -> dict:
    """Worked out from the solves each time, so it cannot drift."""
    days = await solve_days(db, user)
    today = local_date(utcnow(), user.timezone)
    longest = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        longest, previous = max(longest, run), day
    current = run if previous and today - previous <= timedelta(days=1) else 0
    return {
        "current_streak": current,
        "longest_streak": max(longest, user.longest_streak or 0),
        "last_solve_date": previous,
        "calendar_heatmap": [{"date": (today - timedelta(days=i)).isoformat(), "count": days.get(today - timedelta(days=i), 0)}
                             for i in range(29, -1, -1)],
    }
