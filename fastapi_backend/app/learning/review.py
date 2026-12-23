"""
When to bring a problem back. A transparent rule, not a memory model:
  solved alone (at most level 1 help) ... move up one step
  solved with level 2 or 3 ............... repeat the current step
  solved with level 4 to 6 ............... start again at the first step
  stuck or abandoned ..................... come back tomorrow
The steps default to 3, 7 and 21 days; the last one repeats. A late review costs nothing.
"""
from datetime import timedelta

from bson import ObjectId

from ..core.clock import local_date, utcnow

DEFAULT_INTERVALS = (3, 7, 21)


def intervals_of(user) -> tuple[int, ...]:
    saved = (user.learning_preferences or {}).get("review_intervals")
    if isinstance(saved, list) and saved and all(isinstance(d, int) and 1 <= d <= 365 for d in saved):
        return tuple(saved[:6])
    return DEFAULT_INTERVALS


def schedule(stage: int, outcome: str, level: int, intervals: tuple[int, ...]) -> tuple[int, int, str]:
    """(new stage, days until due, why)"""
    if outcome in ("stuck", "abandoned"):
        return 0, 1, "Not finished last time, so it comes back tomorrow."
    if level >= 4:
        return 0, intervals[0], f"Solved with level {level} help, so the steps start again."
    if level >= 2:
        kept = max(stage, 1)
        return kept, intervals[min(kept, len(intervals)) - 1], f"Solved with level {level} help, so this step repeats."
    moved = min(stage + 1, len(intervals))
    return moved, intervals[moved - 1], "Solved without solution help, so the gap grows."


def goal_for(level: int, outcome: str) -> str:
    if outcome in ("stuck", "abandoned"):
        return "Finish it, opening only the levels you need."
    if level <= 1:
        return "Solve it again without solution help."
    return f"Solve it with at most level {level - 1} help."


async def after_attempt(db, user, problem_id: ObjectId, outcome: str, level: int) -> dict:
    user_id = ObjectId(str(user.id))
    key = {"user_id": user_id, "question_id": problem_id}
    item = await db["review_items"].find_one(key) or {}
    stage, days, why = schedule(item.get("stage", 0), outcome, level, intervals_of(user))
    now = utcnow()
    due = local_date(now, user.timezone) + timedelta(days=days)
    changes = {"stage": stage, "due_on": due.isoformat(), "reason": why, "last_outcome": outcome, "last_level": level,
               "goal": goal_for(level, outcome), "last_reviewed_at": now, "updated_at": now}
    await db["review_items"].update_one(
        key, {"$set": changes, "$inc": {"reviews": 1}, "$setOnInsert": {"created_at": now}}, upsert=True)
    return {**key, **changes}
