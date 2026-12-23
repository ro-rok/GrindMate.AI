"""Every collection that holds a learner's data, in one place, so deleting an account misses none."""
from bson import ObjectId

# Add a collection here when it stores a user_id.
USER_COLLECTIONS = (
    "user_questions", "refresh_tokens", "hint_unlocks", "chat_messages", "tutor_sessions", "session_states",
    "tutor_session_metadata", "rate_limits", "tutor_rate_limits", "workspaces", "attempts", "session_events",
    "code_snapshots", "review_items", "daily_queues", "observations", "mistakes", "flashcards", "explanations",
    "challenges", "interviews", "hint_feedback", "llm_usage", "llm_inflight",
)
# Kept for accountability, but stripped of who it was.
ANONYMISE = {"admin_audit_logs": "actor_user_id"}
# Learning records, cleared by "reset progress" (the account and its settings stay).
PROGRESS_COLLECTIONS = tuple(c for c in USER_COLLECTIONS if c not in ("refresh_tokens", "rate_limits", "llm_usage", "llm_inflight"))


async def delete_account(db, user_id: ObjectId) -> None:
    for name in USER_COLLECTIONS:
        await db[name].delete_many({"user_id": user_id})
    for name, field in ANONYMISE.items():
        await db[name].update_many({field: str(user_id)}, {"$set": {field: None, "actor_email": "[deleted account]", "ip_address": None, "user_agent": None}})
    await db["users"].delete_one({"_id": user_id})


async def reset_progress(db, user_id: ObjectId, problem_ids: list | None = None) -> None:
    for name in PROGRESS_COLLECTIONS:
        query = {"user_id": user_id}
        if problem_ids is not None:
            # Records are keyed by question_id (older collections) or problem_id.
            query["$or"] = [{"question_id": {"$in": problem_ids}}, {"problem_id": {"$in": problem_ids}}]
        await db[name].delete_many(query)
    if problem_ids is None:
        await db["users"].update_one({"_id": user_id}, {"$set": {"current_streak": 0, "longest_streak": 0, "last_solve_date": None}})
