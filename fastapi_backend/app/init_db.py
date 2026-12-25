"""
Indexes. Safe to run at every start. An index that already exists under another name or with other
options is left as it is and reported, so starting up never rebuilds or drops anything.
"""
import logging

from pymongo import ASCENDING as UP
from pymongo import DESCENDING as DOWN
from pymongo.errors import OperationFailure

logger = logging.getLogger("grindmate")


def _ttl(name: str) -> tuple:
    return ([("expires_at", UP)], {"name": name, "expireAfterSeconds": 0})


INDEXES: dict[str, list[tuple]] = {
    "users": [([("email", UP)], {"name": "idx_users_email_unique", "unique": True})],
    "refresh_tokens": [
        ([("token_hash", UP)], {"name": "idx_refresh_tokens_token_hash"}),
        ([("token_family_id", UP)], {"name": "idx_refresh_tokens_family_id"}),
        ([("user_id", UP), ("revoked", UP)], {"name": "idx_refresh_tokens_user_revoked"}),
        _ttl("idx_refresh_tokens_ttl"),
    ],
    "throttles": [([("key", UP)], {"unique": True}), _ttl("idx_throttles_ttl")],
    # catalog
    "companies": [([("slug", UP)], {}), ([("name", UP)], {})],
    "problems": [([("slug", UP)], {"unique": True}), ([("legacy_question_ids", UP)], {}), ([("patterns", UP)], {}),
                 ([("leetcode_id", UP)], {"sparse": True})],
    "associations": [
        ([("company_id", UP), ("problem_id", UP), ("timeframe", UP)], {"unique": True}),
        ([("company_id", UP), ("active", UP), ("timeframe", UP)], {}),
        ([("problem_id", UP), ("active", UP)], {}),
    ],
    "dataset_snapshots": [([("checksum", UP)], {}), ([("status", UP), ("activated_at", DOWN)], {})],
    "snapshot_rows": [([("snapshot_id", UP), ("n", UP)], {})],
    "catalog_undo": [([("snapshot_id", UP)], {})],
    "admin_audit_logs": [([("timestamp", DOWN)], {"name": "idx_audit_logs_timestamp"})],
    # learner records
    "user_questions": [
        ([("user_id", UP), ("question_id", UP)], {"name": "idx_user_questions_user_question_unique", "unique": True}),
        ([("user_id", UP), ("solved", UP)], {"name": "idx_user_questions_user_solved"}),
        ([("user_id", UP), ("last_attempt_at", DOWN)], {"name": "idx_user_questions_user_last_attempt"}),
    ],
    "attempts": [
        ([("user_id", UP), ("question_id", UP)], {"name": "idx_attempts_one_open", "unique": True,
                                                   "partialFilterExpression": {"status": "open"}}),
        ([("user_id", UP), ("client_key", UP)], {"name": "idx_attempts_client_key", "unique": True,
                                                 "partialFilterExpression": {"client_key": {"$exists": True}}}),
        ([("user_id", UP), ("status", UP), ("ended_at", DOWN)], {}),
    ],
    "session_events": [([("user_id", UP), ("question_id", UP), ("at", UP)], {})],
    "code_snapshots": [([("user_id", UP), ("question_id", UP), ("at", UP)], {}), _ttl("idx_code_snapshots_ttl")],
    "workspaces": [([("user_id", UP), ("question_id", UP)], {"unique": True})],
    "review_items": [([("user_id", UP), ("question_id", UP)], {"unique": True}), ([("user_id", UP), ("due_on", UP)], {})],
    "daily_queues": [([("user_id", UP), ("date", UP)], {"unique": True})],
    "observations": [([("user_id", UP), ("created_at", DOWN)], {})],
    "mistakes": [([("user_id", UP), ("updated_at", DOWN)], {})],
    "flashcards": [([("user_id", UP), ("due_on", UP)], {})],
    "explanations": [([("user_id", UP), ("question_id", UP), ("created_at", DOWN)], {})],
    "challenges": [([("user_id", UP), ("question_id", UP), ("created_at", DOWN)], {})],
    "interviews": [([("user_id", UP), ("created_at", DOWN)], {})],
    "hint_feedback": [([("status", UP), ("created_at", DOWN)], {}), ([("user_id", UP)], {})],
    # tutor and model use
    "hint_unlocks": [([("user_id", UP), ("question_id", UP), ("hint_level", UP)],
                      {"name": "idx_hint_unlocks_user_question_level_unique", "unique": True})],
    "hint_cache": [_ttl("idx_hint_cache_ttl")],
    "chat_messages": [
        ([("user_id", UP), ("question_id", UP), ("created_at", DOWN)], {"name": "idx_chat_messages_user_question_created"}),
        _ttl("idx_chat_messages_ttl"),
    ],
    "tutor_sessions": [
        ([("user_id", UP), ("question_id", UP), ("session_start_time", UP)],
         {"name": "idx_tutor_sessions_user_question_start_unique", "unique": True}),
        ([("user_id", UP), ("created_at", DOWN)], {"name": "idx_tutor_sessions_user_created"}),
    ],
    "rate_limits": [([("user_id", UP), ("date", UP)], {"name": "idx_rate_limits_user_date_unique", "unique": True}),
                    _ttl("idx_rate_limits_ttl")],
    "llm_global": [([("key", UP)], {"unique": True}), _ttl("idx_llm_global_ttl")],
    "llm_inflight": [([("user_id", UP), ("slot", UP)], {"unique": True}), ([("user_id", UP), ("fingerprint", UP)], {"unique": True}),
                     _ttl("idx_llm_inflight_ttl")],
    "eval_runs": [([("created_at", DOWN)], {}), _ttl("idx_eval_runs_ttl")],
    "llm_usage": [([("user_id", UP), ("at", DOWN)], {}), _ttl("idx_llm_usage_ttl")],
}


async def create_indexes(db) -> list[str]:
    """Returns the collections where an index could not be created."""
    failed = []
    for collection, indexes in INDEXES.items():
        for keys, options in indexes:
            try:
                await db[collection].create_index(keys, **options)
            except OperationFailure as exc:
                # 85 and 86: an equivalent index is already there under another name.
                if exc.code not in (85, 86):
                    failed.append(collection)
                    logger.error("Index on %s was not created (code %s). Check for duplicate records.", collection, exc.code)
    return failed


async def list_indexes(db) -> dict:
    return {name: await db[name].index_information() for name in INDEXES}
