"""Company preparation, the daily plan, revisions, and the knowledge map."""
from datetime import date, timedelta
from typing import Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, field_validator

from ..auth import CurrentUser
from ..catalog import store
from ..core.clock import local_date, utcnow
from ..core.errors import AppError
from ..db import get_database
from ..learning import map as knowledge_map
from ..learning import prep, review

router = APIRouter(tags=["preparation"])


class PlanSettings(BaseModel):
    minutes: int = Field(default=60, ge=15, le=480)
    companies: list[str] = Field(default_factory=list, max_length=prep.MAX_COMPANIES)
    interview_date: str | None = None
    difficulty: Literal["EASY", "MEDIUM", "HARD"] | None = None
    topics: list[str] = Field(default_factory=list, max_length=12)

    @field_validator("interview_date")
    @classmethod
    def real_date(cls, value):
        if value:
            date.fromisoformat(value)
        return value or None


class ItemAction(BaseModel):
    action: Literal["remove", "postpone", "restore"]


class Postpone(BaseModel):
    days: int = Field(default=1, ge=1, le=60)


@router.get("/prep/companies")
async def companies(current_user: CurrentUser, companies: str = Query(max_length=600), timeframe: str = "all_time",
                    difficulty: str | None = None, limit: int = Query(default=100, ge=1, le=500), db=Depends(get_database)):
    out = await prep.combined(db, current_user.id, companies.split(","), timeframe, difficulty)
    out["total_problems"], out["problems"] = len(out["problems"]), out["problems"][:limit]
    return out


@router.get("/prep/queue")
async def today(current_user: CurrentUser, db=Depends(get_database)):
    return await prep.queue(db, current_user)


@router.post("/prep/queue")
async def regenerate(body: PlanSettings, current_user: CurrentUser, db=Depends(get_database)):
    settings = body.model_dump()
    await db["users"].update_one({"_id": ObjectId(str(current_user.id))}, {"$set": {"learning_preferences.prep": settings}})
    return await prep.queue(db, current_user, settings=settings, regenerate=True)


@router.post("/prep/queue/{question_id}")
async def change(question_id: str, body: ItemAction, current_user: CurrentUser, db=Depends(get_database)):
    return await prep.change_item(db, current_user, question_id, body.action)


@router.get("/review")
async def revisions(current_user: CurrentUser, db=Depends(get_database)):
    today = local_date(utcnow(), current_user.timezone)
    rows = await db["review_items"].find({"user_id": ObjectId(str(current_user.id))}).sort("due_on", 1).to_list(length=1000)
    problems = await store.problems_by_id(db, {r["question_id"] for r in rows})
    items = []
    for r in rows:
        p = problems.get(r["question_id"])
        if p:
            items.append({"question_id": str(r["question_id"]), "title": p["title"], "difficulty": p.get("difficulty"),
                          "due_on": r["due_on"], "due": r["due_on"] <= today.isoformat(), "stage": r.get("stage", 0),
                          "reason": r.get("reason"), "goal": r.get("goal"), "last_outcome": r.get("last_outcome"),
                          "last_level": r.get("last_level", 0), "reviews": r.get("reviews", 0)})
    return {"today": today.isoformat(), "intervals": list(review.intervals_of(current_user)),
            "due": [i for i in items if i["due"]], "upcoming": [i for i in items if not i["due"]][:50]}


@router.post("/review/{question_ref}/postpone")
async def postpone(question_ref: str, body: Postpone, current_user: CurrentUser, db=Depends(get_database)):
    problem = await store.require_problem(db, question_ref)
    due = (local_date(utcnow(), current_user.timezone) + timedelta(days=body.days)).isoformat()
    result = await db["review_items"].update_one({"user_id": ObjectId(str(current_user.id)), "question_id": problem["_id"]},
                                                 {"$set": {"due_on": due}})
    if not result.matched_count:
        raise AppError(404, "That problem is not scheduled for revision.")
    return {"due_on": due}


@router.get("/learning/map")
async def knowledge(current_user: CurrentUser, db=Depends(get_database)):
    return await knowledge_map.knowledge(db, current_user.id)


@router.get("/learning/paths")
async def paths(current_user: CurrentUser, db=Depends(get_database)):
    states = {n["id"]: n for n in (await knowledge_map.knowledge(db, current_user.id))["nodes"]}
    return {"paths": [{**p, "nodes": [{k: states[i][k] for k in ("id", "title", "about", "prerequisites", "state", "topics")}
                                      for i in p["nodes"]]} for p in knowledge_map.PATHS]}


@router.get("/learning/nodes/{node_id}/problems")
async def node_problems(node_id: str, current_user: CurrentUser, db=Depends(get_database)):
    node = knowledge_map.BY_ID.get(node_id)
    if not node:
        raise AppError(404, "Unknown topic")
    solved = await store.solved_ids(db, current_user.id)
    pattern = "|".join(node["topics"]).replace("(", r"\(").replace(")", r"\)")
    rows = await db["problems"].find({"topics": {"$regex": pattern}, "removed": {"$ne": True}},
                                     {"title": 1, "difficulty": 1, "topics": 1, "link": 1}).limit(600).to_list(length=600)
    order = {"EASY": 0, "MEDIUM": 1, "HARD": 2}
    rows = [p for p in rows if node_id in knowledge_map.nodes_of(p)]
    rows.sort(key=lambda p: (order.get(p.get("difficulty"), 1), p.get("title", "")))
    return {"node": node, "problems": [{"id": str(p["_id"]), "title": p["title"], "difficulty": p.get("difficulty"),
                                        "link": p.get("link"), "solved": str(p["_id"]) in solved} for p in rows[:60]]}
