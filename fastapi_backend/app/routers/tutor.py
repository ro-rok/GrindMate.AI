"""Hints, chat, quick questions and tutor sessions. All model calls go through tutor.pipeline."""
from bson import ObjectId
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from ..auth import CurrentUser
from ..catalog import store
from ..core.clock import aware, utcnow
from ..core.errors import AppError, oid
from ..db import get_database
from ..learning import progress
from ..llm import quota
from ..models.question import topics_to_text
from ..tutor import pipeline

router = APIRouter(tags=["tutor"])


class HintRequest(BaseModel):
    override: bool = False  # kept so older clients are not rejected; levels always open in order
    language: str | None = Field(default=None, max_length=20)
    blind: bool = False  # keep topic and pattern labels out of the prompt


class QuickRequest(BaseModel):
    message: str = Field(max_length=20_000)
    tutor_mode: str = "socratic"
    code: str | None = Field(default=None, max_length=100_000)


class ChatRequest(BaseModel):
    question_id: str = Field(max_length=200)
    message: str = Field(max_length=20_000)
    tutor_mode: str = "socratic"
    user_code: str | None = Field(default=None, max_length=100_000)
    language: str | None = Field(default=None, max_length=20)
    blind: bool = False


class SessionStart(BaseModel):
    question_id: str = Field(max_length=200)


class SessionUpdate(BaseModel):
    session_id: str
    elapsed_time: int = Field(ge=0, le=7 * 24 * 3600)
    state: str | None = Field(default=None, max_length=30)
    hints_used: int | None = Field(default=None, ge=0, le=6)


class SessionEnd(BaseModel):
    session_id: str
    final_state: str = Field(max_length=30)
    total_time: int = Field(ge=0, le=7 * 24 * 3600)


@router.get("/questions/rate-budget")
async def rate_budget(current_user: CurrentUser, db=Depends(get_database)):
    return await quota.budget(db, str(current_user.id), current_user.timezone)


@router.get("/questions/{question_ref}/hints")
async def hints(question_ref: str, current_user: CurrentUser, db=Depends(get_database)):
    problem = await store.require_problem(db, question_ref)
    return {"question_id": str(problem["_id"]),
            "unlocked_levels": await pipeline.opened_levels(db, str(current_user.id), problem["_id"])}


@router.post("/questions/{question_ref}/hints/{level}/unlock")
async def unlock(question_ref: str, level: int, current_user: CurrentUser, request: HintRequest | None = None,
                 db=Depends(get_database)):
    request = request or HintRequest()
    out = await pipeline.hint(db, current_user, question_ref, level, language=request.language, blind=request.blind)
    budget = await quota.budget(db, str(current_user.id), current_user.timezone)
    return {"hint_level": out["level"], "hint_content": out["content"], "tokens_used": out["tokens"], "cached": out["cached"],
            "model": (out["meta"] or {}).get("model"), "rate_budget_remaining": budget["requests_remaining"]}


@router.post("/questions/{question_ref}/chat")
@router.post("/questions/{question_ref}/chat.json")
async def quick_question(question_ref: str, body: QuickRequest, current_user: CurrentUser, db=Depends(get_database)):
    out = await pipeline.chat(db, current_user, question_ref, body.message, mode=body.tutor_mode, code=body.code, purpose="quick")
    budget = await quota.budget(db, str(current_user.id), current_user.timezone)
    usage = None if out["meta"]["own_key"] else {"requests_left": budget["requests_remaining"], "request_limit": budget["request_limit"]}
    return {"reply": out["text"], "response": out["text"], "help_level": out["help_level"], "model": out["meta"]["model"], "usage": usage}


async def _session(db, user_id: str, problem_id: ObjectId) -> dict:
    """One running tutor session per problem."""
    key = {"user_id": ObjectId(user_id), "question_id": problem_id, "session_end_time": None}
    found = await db["tutor_sessions"].find_one(key, sort=[("session_start_time", -1)])
    if found:
        return found
    now = utcnow()
    doc = {**key, "session_start_time": now, "tutor_mode": "socratic", "messages_count": 0, "solved": False,
           "time_spent_seconds": 0, "final_state": "not_started", "created_at": now, "updated_at": now}
    doc["_id"] = (await db["tutor_sessions"].insert_one(doc)).inserted_id
    return doc


@router.post("/tutor/chat")
async def chat(body: ChatRequest, current_user: CurrentUser, db=Depends(get_database)):
    problem = await store.require_problem(db, body.question_id)
    session = await _session(db, str(current_user.id), problem["_id"])
    out = await pipeline.chat(db, current_user, body.question_id, body.message, mode=body.tutor_mode, code=body.user_code,
                              language=body.language, session_id=session["_id"], blind=body.blind,
                              purpose="review" if body.tutor_mode == "code_review" else "chat")
    await db["tutor_sessions"].update_one(
        {"_id": session["_id"]}, {"$inc": {"messages_count": 2}, "$set": {"tutor_mode": body.tutor_mode[:20], "updated_at": utcnow()}})
    levels = await pipeline.opened_levels(db, str(current_user.id), problem["_id"])
    budget = await quota.budget(db, str(current_user.id), current_user.timezone)
    return {"response_text": out["text"], "hints_used_count": len(levels), "help_level": out["help_level"],
            "session_id": str(session["_id"]), "tokens_remaining": budget["tokens_remaining"],
            "requests_remaining": budget["requests_remaining"], "model": out["meta"]["model"],
            "effort": out["meta"]["effort"], "own_key": out["meta"]["own_key"]}


@router.post("/tutor/session/initialize")
async def start_session(body: SessionStart, current_user: CurrentUser, db=Depends(get_database)):
    problem = await store.require_problem(db, body.question_id)
    session = await _session(db, str(current_user.id), problem["_id"])
    await progress.open_attempt(db, current_user.id, problem["_id"])
    return {"session_id": str(session["_id"]), "message": "Session initialized successfully"}


async def _own_session(db, user_id: str, session_id: str, changes: dict) -> dict:
    session = await db["tutor_sessions"].find_one_and_update(
        {"_id": oid(session_id, "session_id"), "user_id": ObjectId(user_id)}, {"$set": {**changes, "updated_at": utcnow()}})
    if not session:
        raise AppError(404, "Session not found")
    return session


@router.post("/tutor/session/update")
async def update_session(body: SessionUpdate, current_user: CurrentUser, db=Depends(get_database)):
    changes = {"time_spent_seconds": body.elapsed_time}
    if body.state:
        changes["final_state"] = body.state
    await _own_session(db, str(current_user.id), body.session_id, changes)
    return {"success": True}


@router.post("/tutor/session/end")
async def end_session(body: SessionEnd, current_user: CurrentUser, db=Depends(get_database)):
    # Marking the problem solved is the solve route's job; this only closes the tutor session.
    await _own_session(db, str(current_user.id), body.session_id, {
        "session_end_time": utcnow(), "final_state": body.final_state, "time_spent_seconds": body.total_time,
        "solved": body.final_state == "solved"})
    return {"success": True, "message": "Session ended successfully"}


@router.get("/tutor/sessions")
async def sessions(current_user: CurrentUser, limit: int = Query(default=20, ge=1, le=100), db=Depends(get_database)):
    user_id = ObjectId(str(current_user.id))
    rows = await db["tutor_sessions"].find({"user_id": user_id}).sort("session_start_time", -1).limit(limit).to_list(length=limit)
    problems = await store.problems_by_id(db, {r["question_id"] for r in rows})
    out = []
    for row in rows:
        problem = problems.get(row["question_id"], {})
        levels = await pipeline.opened_levels(db, str(current_user.id), row["question_id"])
        topics = [t.strip() for t in (topics_to_text(problem.get("topics")) or "").split(",") if t.strip()]
        out.append({
            "session_id": str(row["_id"]), "question_id": str(row["question_id"]),
            "question_title": problem.get("title", "Removed question"), "question_difficulty": problem.get("difficulty", "MEDIUM"),
            "date": aware(row["session_start_time"]).isoformat(), "tutor_mode": row.get("tutor_mode", "socratic"),
            "hints_used": len(levels), "solved": bool(row.get("solved")), "time_spent_seconds": row.get("time_spent_seconds", 0),
            # Only what older versions stored; nothing is generated or guessed here.
            "ai_summary": row.get("ai_summary"), "weaknesses_detected": row.get("weaknesses_detected", []),
            "recurring_mistakes": row.get("recurring_mistakes", []),
            "recommended_topics": row.get("recommended_topics") or (topics[:3] if len(levels) >= 3 else []),
            "recommended_questions": [],
        })
    return {"sessions": out}


@router.post("/tutor/reset")
async def reset(body: SessionStart, current_user: CurrentUser, db=Depends(get_database)):
    problem = await store.require_problem(db, body.question_id)
    await pipeline.reset_conversation(db, str(current_user.id), problem["_id"])
    return {"message": "Tutor conversation reset successfully"}
