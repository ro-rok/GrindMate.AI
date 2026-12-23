"""
Interview memory: observations worked out from recorded attempts, a mistake notebook the learner
controls, and flashcards made from it. An AI suggestion stays a suggestion until confirmed.
"""
from datetime import timedelta
from typing import Literal

from bson import ObjectId
from pydantic import BaseModel, Field

from ..catalog import store
from ..core.clock import aware, local_date, utcnow
from ..core.errors import AppError, oid
from ..llm import structured
from ..tutor import pipeline, prompts
from . import map as knowledge_map
from .practice import SYSTEM, public as _public

CATEGORIES = ("understanding", "approach", "edge_case", "complexity", "implementation", "off_by_one", "other")
CARD_INTERVALS = (1, 3, 7, 21)


def public(doc: dict) -> dict:
    if doc.get("question_id") is None:
        out = _public({**doc, "question_id": ""})
        out["question_id"] = None
        return out
    return _public(doc)


async def own(db, collection: str, user_id, ref: str) -> dict:
    doc = await db[collection].find_one({"_id": oid(ref), "user_id": ObjectId(str(user_id))})
    if not doc:
        raise AppError(404, "Not found")
    return doc


# ---- observations ----

async def observations(db, user_id) -> list[dict]:
    """Only statements that point at specific attempts. Dismissed ones stay dismissed."""
    uid = ObjectId(str(user_id))
    attempts = await knowledge_map.finished_attempts(db, user_id)
    ids = list({a["question_id"] for a in attempts})
    problems = {p["_id"]: p async for p in db["problems"].find({"_id": {"$in": ids}}, {"topics": 1, "title": 1})}
    found: dict[str, tuple[str, list]] = {}
    for node in knowledge_map.NODES:
        rows = [a for a in attempts if node["id"] in knowledge_map.nodes_of(problems.get(a["question_id"], {}))]
        heavy = [a for a in rows if a.get("max_level", 0) >= 4 and a.get("outcome") == "solved_assisted"]
        stuck = [a for a in rows if a.get("outcome") in ("stuck", "abandoned")]
        alone = [a for a in rows if a.get("outcome") == "solved_independent"]
        for key, chosen, text in (
            (f"heavy_help:{node['id']}", heavy, "You opened level 4 or higher before solving {n} problems in {t}."),
            (f"unfinished:{node['id']}", stuck, "{n} attempts in {t} ended unfinished."),
            (f"alone:{node['id']}", alone, "You solved {n} attempts in {t} without solution help."),
        ):
            if len(chosen) >= 2:
                found[key] = (text.format(n=len(chosen), t=node["title"].lower()), chosen[-6:])
    for key, (text, rows) in found.items():
        evidence = [{"attempt_id": str(a["_id"]), "question_id": str(a["question_id"]),
                     "title": problems.get(a["question_id"], {}).get("title", ""), "outcome": a.get("outcome"),
                     "at": aware(a["ended_at"]).isoformat()} for a in rows]
        await db["observations"].update_one(
            {"user_id": uid, "key": key},
            {"$set": {"text": text, "evidence": evidence, "updated_at": utcnow()},
             "$setOnInsert": {"created_at": utcnow(), "status": "active", "correction": ""}}, upsert=True)
    # A statement whose evidence has gone (progress reset, attempt retracted) goes with it.
    await db["observations"].delete_many({"user_id": uid, "key": {"$nin": list(found)}, "status": "active", "correction": ""})
    rows = await db["observations"].find({"user_id": uid, "status": "active"}).sort("updated_at", -1).to_list(length=100)
    return [public({**r, "question_id": None}) for r in rows]


# ---- mistakes ----

class Suggestion(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    category: Literal["understanding", "approach", "edge_case", "complexity", "implementation", "off_by_one", "other"]
    description: str = Field(min_length=10, max_length=600)
    correction: str = Field(min_length=10, max_length=600)


class Suggestions(BaseModel):
    mistakes: list[Suggestion] = Field(max_length=3)


async def add_mistake(db, user_id, data: dict, *, question_id=None, source="manual") -> dict:
    now = utcnow()
    doc = {"user_id": ObjectId(str(user_id)), "question_id": question_id, **data, "source": source,
           "status": "confirmed" if source == "manual" else "suggested", "review_status": "open",
           "created_at": now, "updated_at": now}
    doc["_id"] = (await db["mistakes"].insert_one(doc)).inserted_id
    return public(doc)


async def suggest_mistakes(db, user, question_ref: str) -> list[dict]:
    problem = await store.require_problem(db, question_ref)
    draft = await db["workspaces"].find_one({"user_id": ObjectId(str(user.id)), "question_id": problem["_id"]}) or {}
    history = await pipeline.recent_history(db, str(user.id), problem["_id"])
    if not (draft.get("code") or draft.get("notes") or history):
        raise AppError(400, "Write some code or notes, or talk it through with the tutor, before asking for mistakes.")
    tag = prompts.new_tag()
    said = "\n".join(f"{m['role']}: {m['content']}" for m in history)
    blocks = {"draft_code": draft.get("code", "")[:8000], "notes": draft.get("notes", "")[:3000], "conversation": said[:6000]}
    content = prompts.problem_block(tag, problem, level=1, blind=True) + "".join(
        f'\n\n<{tag} name="{k}">\n{v.replace(tag, "data")}\n</{tag}>' for k, v in blocks.items())
    obj, _ = await structured.generate(
        db, user, system=SYSTEM.format(tag=tag) + " List at most three mistakes the material actually shows the learner making. "
        "Quote or point at the evidence in the description. If it shows none, return an empty list.",
        content=content, model=Suggestions, purpose="mistakes")
    return [await add_mistake(db, user.id, s.model_dump(), question_id=problem["_id"], source="ai") for s in obj.mistakes]


# ---- flashcards ----

async def add_card(db, user, data: dict, *, question_id=None, evidence: dict | None = None) -> dict:
    now = utcnow()
    doc = {"user_id": ObjectId(str(user.id)), "question_id": question_id, "front": data["front"], "back": data["back"],
           "evidence": evidence, "stage": 0, "reviews": 0, "due_on": local_date(now, user.timezone).isoformat(),
           "created_at": now, "updated_at": now}
    doc["_id"] = (await db["flashcards"].insert_one(doc)).inserted_id
    return public(doc)


async def card_from_mistake(db, user, mistake_id: str) -> dict:
    mistake = await own(db, "mistakes", user.id, mistake_id)
    if mistake["status"] != "confirmed":
        raise AppError(409, "Confirm the mistake first, so cards are only made from things you agree with.")
    existing = await db["flashcards"].find_one({"user_id": mistake["user_id"], "evidence.mistake_id": str(mistake["_id"])})
    if existing:
        return public(existing)
    where = ""
    if mistake.get("question_id"):
        problem = await db["problems"].find_one({"_id": mistake["question_id"]}, {"title": 1})
        where = f"{problem['title']}: " if problem else ""
    return await add_card(db, user, {"front": f"{where}{mistake['title']}. What went wrong, and what do you do instead?",
                                     "back": f"{mistake.get('description', '')}\n\nInstead: {mistake.get('correction', '')}".strip()},
                          question_id=mistake.get("question_id"), evidence={"mistake_id": str(mistake["_id"])})


async def review_card(db, user, card_id: str, result: str) -> dict:
    card = await own(db, "flashcards", user.id, card_id)
    stage = min(card.get("stage", 0) + 1, len(CARD_INTERVALS)) if result == "good" else 0
    days = CARD_INTERVALS[stage - 1] if stage else 1
    changes = {"stage": stage, "due_on": (local_date(utcnow(), user.timezone) + timedelta(days=days)).isoformat(),
               "updated_at": utcnow()}
    await db["flashcards"].update_one({"_id": card["_id"]}, {"$set": changes, "$inc": {"reviews": 1}})
    return public({**card, **changes, "reviews": card.get("reviews", 0) + 1})
