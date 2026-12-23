"""
Every tutor reply goes through here: hints, chat, quick questions and draft notes.

request -> problem (from the catalog) -> the learner's help level -> prompt -> model and key ->
quota -> call -> level check (one rewrite, else withhold) -> store.
"""
import hashlib
from datetime import timedelta

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from ..catalog.content import ensure_content, statement_parts
from ..catalog.store import require_problem
from ..config import get_settings
from ..core.clock import utcnow
from ..core.errors import AppError
from ..learning import progress
from ..llm import service as llm
from . import policy, prompts, validate

MAX_MESSAGE = 4000
MAX_CODE = 20_000
HISTORY_MESSAGES = 8
HISTORY_CHARS = 2000


async def opened_levels(db, user_id: str, problem_id: ObjectId) -> list[int]:
    rows = await db["hint_unlocks"].find({"user_id": ObjectId(user_id), "question_id": problem_id}).to_list(length=20)
    return sorted({r["hint_level"] for r in rows if 1 <= r.get("hint_level", 0) <= 6})


def _ceiling(levels: list[int]) -> int:
    return max(levels, default=1)


async def recent_history(db, user_id: str, problem_id: ObjectId) -> list[dict]:
    """The latest turns, oldest first. Hint texts are stored separately and are not conversation."""
    rows = await db["chat_messages"].find(
        {"user_id": ObjectId(user_id), "question_id": problem_id, "hint_level": None, "cached": {"$ne": True}}
    ).sort([("created_at", -1), ("seq", -1), ("_id", -1)]).limit(HISTORY_MESSAGES).to_list(length=HISTORY_MESSAGES)
    rows.reverse()
    while rows and rows[0].get("role") != "user":
        rows.pop(0)
    return [{"role": r["role"], "content": str(r.get("content", ""))[:HISTORY_CHARS]} for r in rows
            if r.get("role") in ("user", "assistant") and r.get("content")]


async def _checked_reply(db, user, *, system, messages, level, context, purpose, selection):
    """One rewrite if the reply breaks its level; after that it is withheld."""
    result, meta = await llm.generate(db, user, system=system, messages=messages, purpose=purpose, selection=selection)
    problems = validate.violations(result.text, level, context)
    if problems:
        retry = messages + [
            {"role": "assistant", "content": result.text[:HISTORY_CHARS * 2]},
            {"role": "user", "content": f"That reply went past help level {level}: {'; '.join(problems)}. Rewrite it within the level."},
        ]
        result, meta = await llm.generate(db, user, system=system, messages=retry, purpose=f"{purpose}_rewrite", selection=selection)
        if validate.violations(result.text, level, context):
            raise AppError(502, "The reply went past your help level, so it was not shown. Try again, or open the next level.",
                           code="withheld")
        meta["rewritten"] = True
    return result, meta


def _context(problem: dict, *texts: str | None) -> str:
    parts = statement_parts(problem)
    return " ".join([problem.get("title", ""), parts["statement"], parts["constraints"], *[t or "" for t in texts]])


async def chat(db, user, question_ref: str, message: str, *, mode: str | None = None, code: str | None = None,
               language: str | None = None, session_id: ObjectId | None = None, purpose: str = "chat",
               selection=None, blind: bool = False, ceiling: int | None = None) -> dict:
    message = (message or "").strip()
    if not message:
        raise AppError(400, "Write a question first.", code="empty", extra={"invalid_fields": ["message"]})
    if len(message) > MAX_MESSAGE:
        raise AppError(400, f"Keep the question under {MAX_MESSAGE} characters.", code="too_long", extra={"invalid_fields": ["message"]})
    if code and len(code) > MAX_CODE:
        raise AppError(400, f"The code is over {MAX_CODE} characters. Send the part you mean.", code="too_long",
                       extra={"invalid_fields": ["user_code"]})
    problem = await ensure_content(db, await require_problem(db, question_ref))
    mode = policy.mode_of(mode)
    levels = await opened_levels(db, str(user.id), problem["_id"])
    level = min(ceiling or 6, _ceiling(levels))
    tag = prompts.new_tag()
    messages = await recent_history(db, str(user.id), problem["_id"])
    messages.append({"role": "user", "content": prompts.user_message(tag, problem, level, message, code=code, language=language, blind=blind)})
    result, meta = await _checked_reply(
        db, user, system=prompts.system_prompt(level, mode, tag, language), messages=messages, level=level,
        context=_context(problem, message, code), purpose=purpose, selection=selection or llm.resolve(user))

    await progress.note_tutor(db, str(user.id), problem["_id"], purpose)
    now = utcnow()
    base = {"user_id": ObjectId(str(user.id)), "question_id": problem["_id"], "session_id": session_id, "tutor_mode": mode,
            "hint_level": None, "help_level": level, "expires_at": now + timedelta(days=get_settings().tutor_retention_days)}
    await db["chat_messages"].insert_many([
        {**base, "role": "user", "content": message, "created_at": now, "seq": 0, "tokens_used": 0},
        {**base, "role": "assistant", "content": result.text, "created_at": now, "seq": 1,
         "tokens_used": result.total_tokens, "model": meta["model"], "prompt_version": prompts.PROMPT_VERSION},
    ])
    return {"text": result.text, "help_level": level, "problem": problem, "meta": {**meta, "prompt_version": prompts.PROMPT_VERSION}}


def _hint_key(problem: dict, level: int, language: str | None, selection) -> str:
    parts = statement_parts(problem)
    content = hashlib.sha256("|".join([problem.get("title", ""), *parts.values()]).encode()).hexdigest()
    lang = language if level >= 5 and language in prompts.LANGUAGES else ""
    raw = "|".join([str(problem["_id"]), content, str(level), lang, prompts.PROMPT_VERSION,
                    selection.model.provider, selection.model.id, selection.effort])
    return hashlib.sha256(raw.encode()).hexdigest()


async def hint(db, user, question_ref: str, level: int, *, language: str | None = None, blind: bool = False) -> dict:
    """Open one hint level. Levels open in order; a level already opened returns the same text."""
    if level not in policy.LEVELS:
        raise AppError(400, "Hint levels run from 1 to 6.", code="level")
    problem = await ensure_content(db, await require_problem(db, question_ref))
    user_id, problem_id = ObjectId(str(user.id)), problem["_id"]
    levels = await opened_levels(db, str(user.id), problem_id)
    row = await db["hint_unlocks"].find_one({"user_id": user_id, "question_id": problem_id, "hint_level": level})
    if row and row.get("content"):
        await progress.note_hint(db, str(user.id), problem_id, level)
        return {"level": level, "content": row["content"], "cached": True, "tokens": 0, "meta": row.get("meta"), "problem": problem}
    if not row and level > 1 and level - 1 not in levels:
        raise AppError(400, f"Open level {level - 1} before level {level}.", code="level_order")

    selection = llm.resolve(user)
    key = _hint_key(problem, level, language, selection)
    # A shared entry is only ever written from a request without learner text, on the server's key.
    shared = None if selection.own or blind else await db["hint_cache"].find_one({"_id": key})
    if shared:
        content, meta, tokens = shared["content"], shared["meta"], 0
    else:
        tag = prompts.new_tag()
        messages = [{"role": "user", "content": prompts.user_message(tag, problem, level, prompts.hint_request(level),
                                                                     language=language, blind=blind)}]
        result, meta = await _checked_reply(
            db, user, system=prompts.system_prompt(level, "socratic", tag, language), messages=messages, level=level,
            context=_context(problem), purpose="hint", selection=selection)
        content, tokens = result.text, result.total_tokens
        meta = {**meta, "prompt_version": prompts.PROMPT_VERSION}
        if not selection.own and not blind:
            await db["hint_cache"].update_one(
                {"_id": key}, {"$setOnInsert": {"content": content, "meta": meta, "expires_at": utcnow() + timedelta(days=30)}}, upsert=True)

    record = {"user_id": user_id, "question_id": problem_id, "hint_level": level}
    try:
        await db["hint_unlocks"].update_one(
            record, {"$set": {"content": content, "meta": meta}, "$setOnInsert": {"unlocked_at": utcnow()}}, upsert=True)
    except DuplicateKeyError:
        pass  # the same level was opened twice at once; the first row stands
    await progress.note_hint(db, str(user.id), problem_id, level)
    stored = await db["hint_unlocks"].find_one(record)
    return {"level": level, "content": stored.get("content") or content, "cached": bool(shared), "tokens": tokens,
            "meta": stored.get("meta") or meta, "problem": problem}


async def reset_conversation(db, user_id: str, problem_id: ObjectId) -> None:
    """Forget the conversation. Opened hint levels stay: they record how much help was used."""
    await db["chat_messages"].delete_many({"user_id": ObjectId(user_id), "question_id": problem_id})
