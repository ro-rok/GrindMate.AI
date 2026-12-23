"""Practice exercises, the mistake notebook, observations and flashcards."""
from typing import Literal

from bson import ObjectId
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..auth import CurrentUser
from ..catalog import store
from ..core.clock import local_date, utcnow
from ..core.errors import AppError, oid
from ..db import get_database
from ..learning import memory, practice

router = APIRouter(tags=["practice"])

Observed = Literal["not_run", "passed", "failed", "error", "time_limit"]
Category = Literal["understanding", "approach", "edge_case", "complexity", "implementation", "off_by_one", "other"]


class PatternStart(BaseModel):
    company: str | None = Field(default=None, max_length=80)


class PatternGuess(BaseModel):
    guess: str = Field(min_length=1, max_length=80)
    reasoning: str = Field(default="", max_length=1000)


class Answer(BaseModel):
    answer: str = Field(min_length=1, max_length=2000)


class EdgeCase(BaseModel):
    input: str = Field(min_length=1, max_length=400)
    expected_output: str = Field(default="", max_length=300)
    reason: str = Field(default="", max_length=300)


class Observation(BaseModel):
    observed_result: Observed
    observed_output: str = Field(default="", max_length=300)


class Explanation(BaseModel):
    main_idea: str = Field(min_length=1, max_length=2000)
    correctness: str = Field(default="", max_length=2000)
    complexity: str = Field(default="", max_length=600)
    assumptions: str = Field(default="", max_length=1000)
    edge_cases: str = Field(default="", max_length=1000)
    feedback: bool = False


class ObservationEdit(BaseModel):
    correction: str | None = Field(default=None, max_length=600)
    status: Literal["active", "dismissed"] | None = None


class Mistake(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    category: Category = "other"
    description: str = Field(default="", max_length=600)
    correction: str = Field(default="", max_length=600)
    question_id: str | None = Field(default=None, max_length=200)


class MistakeEdit(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=120)
    category: Category | None = None
    description: str | None = Field(default=None, max_length=600)
    correction: str | None = Field(default=None, max_length=600)
    status: Literal["suggested", "confirmed"] | None = None
    review_status: Literal["open", "reviewing", "resolved"] | None = None


class Card(BaseModel):
    front: str = Field(min_length=3, max_length=600)
    back: str = Field(min_length=1, max_length=1500)
    question_id: str | None = Field(default=None, max_length=200)


class CardEdit(BaseModel):
    front: str | None = Field(default=None, min_length=3, max_length=600)
    back: str | None = Field(default=None, min_length=1, max_length=1500)


class CardReview(BaseModel):
    result: Literal["again", "good"]


def _uid(user) -> ObjectId:
    return ObjectId(str(user.id))


async def _problem_id(db, ref: str | None):
    return (await store.require_problem(db, ref))["_id"] if ref else None


# ---- blind patterns, constraints, edge cases, explanations ----

@router.post("/practice/pattern-challenges", status_code=201)
async def start_pattern(body: PatternStart, current_user: CurrentUser, db=Depends(get_database)):
    return await practice.new_pattern_challenge(db, current_user, body.company)


@router.post("/practice/pattern-challenges/{challenge_id}/answer")
async def guess_pattern(challenge_id: str, body: PatternGuess, current_user: CurrentUser, db=Depends(get_database)):
    return await practice.answer_pattern(db, current_user, challenge_id, body.guess, body.reasoning)


@router.post("/questions/{question_ref}/challenges/constraint", status_code=201)
async def new_constraint(question_ref: str, current_user: CurrentUser, db=Depends(get_database)):
    return await practice.constraint_challenge(db, current_user, question_ref)


@router.post("/practice/constraints/{challenge_id}/answer")
async def answer_constraint(challenge_id: str, body: Answer, current_user: CurrentUser, db=Depends(get_database)):
    return await practice.answer_constraint(db, current_user, challenge_id, body.answer)


@router.get("/questions/{question_ref}/edge-cases")
async def edge_cases(question_ref: str, current_user: CurrentUser, db=Depends(get_database)):
    rows = await db["challenges"].find(
        {"user_id": _uid(current_user), "question_id": await _problem_id(db, question_ref), "kind": "edge_case"}
    ).sort("created_at", 1).to_list(length=100)
    return {"cases": [practice.public(r) for r in rows]}


@router.post("/questions/{question_ref}/edge-cases", status_code=201)
async def add_edge_case(question_ref: str, body: EdgeCase, current_user: CurrentUser, db=Depends(get_database)):
    return await practice.add_case(db, current_user, question_ref, body.model_dump())


@router.post("/questions/{question_ref}/edge-cases/suggest", status_code=201)
async def suggest_edge_cases(question_ref: str, current_user: CurrentUser, db=Depends(get_database)):
    return {"cases": await practice.suggest_cases(db, current_user, question_ref)}


@router.patch("/practice/edge-cases/{case_id}")
async def observe(case_id: str, body: Observation, current_user: CurrentUser, db=Depends(get_database)):
    key = {"_id": oid(case_id), "user_id": _uid(current_user), "kind": "edge_case"}
    doc = await db["challenges"].find_one_and_update(key, {"$set": body.model_dump()})
    if not doc:
        raise AppError(404, "Not found")
    return practice.public({**doc, **body.model_dump()})


@router.delete("/practice/edge-cases/{case_id}", status_code=204)
async def delete_case(case_id: str, current_user: CurrentUser, db=Depends(get_database)):
    await db["challenges"].delete_one({"_id": oid(case_id), "user_id": _uid(current_user), "kind": "edge_case"})


@router.get("/questions/{question_ref}/explanations")
async def explanations(question_ref: str, current_user: CurrentUser, db=Depends(get_database)):
    rows = await db["explanations"].find(
        {"user_id": _uid(current_user), "question_id": await _problem_id(db, question_ref)}).sort("created_at", -1).to_list(length=20)
    return {"explanations": [practice.public(r) for r in rows]}


@router.post("/questions/{question_ref}/explanations", status_code=201)
async def explain(question_ref: str, body: Explanation, current_user: CurrentUser, db=Depends(get_database)):
    return await practice.explain(db, current_user, question_ref, body.model_dump(exclude={"feedback"}), body.feedback)


# ---- memory ----

@router.get("/memory/observations")
async def observations(current_user: CurrentUser, db=Depends(get_database)):
    return {"observations": await memory.observations(db, current_user.id)}


@router.patch("/memory/observations/{observation_id}")
async def edit_observation(observation_id: str, body: ObservationEdit, current_user: CurrentUser, db=Depends(get_database)):
    doc = await memory.own(db, "observations", current_user.id, observation_id)
    changes = body.model_dump(exclude_none=True)
    if changes:
        await db["observations"].update_one({"_id": doc["_id"]}, {"$set": changes})
    return memory.public({**doc, **changes, "question_id": None})


@router.get("/memory/mistakes")
async def mistakes(current_user: CurrentUser, status: str | None = None, db=Depends(get_database)):
    query = {"user_id": _uid(current_user), **({"status": status} if status in ("suggested", "confirmed") else {})}
    rows = await db["mistakes"].find(query).sort("updated_at", -1).to_list(length=500)
    titles = await store.problems_by_id(db, {r["question_id"] for r in rows if r.get("question_id")})
    return {"mistakes": [{**memory.public(r), "title_of_problem": titles.get(r.get("question_id"), {}).get("title")} for r in rows],
            "categories": list(memory.CATEGORIES)}


@router.post("/memory/mistakes", status_code=201)
async def add_mistake(body: Mistake, current_user: CurrentUser, db=Depends(get_database)):
    return await memory.add_mistake(db, current_user.id, body.model_dump(exclude={"question_id"}),
                                    question_id=await _problem_id(db, body.question_id))


@router.post("/questions/{question_ref}/mistakes/suggest", status_code=201)
async def suggest_mistakes(question_ref: str, current_user: CurrentUser, db=Depends(get_database)):
    return {"mistakes": await memory.suggest_mistakes(db, current_user, question_ref)}


@router.patch("/memory/mistakes/{mistake_id}")
async def edit_mistake(mistake_id: str, body: MistakeEdit, current_user: CurrentUser, db=Depends(get_database)):
    doc = await memory.own(db, "mistakes", current_user.id, mistake_id)
    changes = {**body.model_dump(exclude_none=True), "updated_at": utcnow()}
    await db["mistakes"].update_one({"_id": doc["_id"]}, {"$set": changes})
    return memory.public({**doc, **changes})


@router.delete("/memory/mistakes/{mistake_id}", status_code=204)
async def delete_mistake(mistake_id: str, current_user: CurrentUser, db=Depends(get_database)):
    await db["mistakes"].delete_one({"_id": oid(mistake_id), "user_id": _uid(current_user)})


@router.get("/memory/flashcards")
async def flashcards(current_user: CurrentUser, db=Depends(get_database)):
    today = local_date(utcnow(), current_user.timezone).isoformat()
    rows = await db["flashcards"].find({"user_id": _uid(current_user)}).sort("due_on", 1).to_list(length=1000)
    return {"due": [memory.public(r) for r in rows if r["due_on"] <= today],
            "later": [memory.public(r) for r in rows if r["due_on"] > today]}


@router.post("/memory/flashcards", status_code=201)
async def add_card(body: Card, current_user: CurrentUser, db=Depends(get_database)):
    return await memory.add_card(db, current_user, body.model_dump(), question_id=await _problem_id(db, body.question_id))


@router.post("/memory/mistakes/{mistake_id}/flashcard", status_code=201)
async def card_from_mistake(mistake_id: str, current_user: CurrentUser, db=Depends(get_database)):
    return await memory.card_from_mistake(db, current_user, mistake_id)


@router.patch("/memory/flashcards/{card_id}")
async def edit_card(card_id: str, body: CardEdit, current_user: CurrentUser, db=Depends(get_database)):
    doc = await memory.own(db, "flashcards", current_user.id, card_id)
    changes = {**body.model_dump(exclude_none=True), "updated_at": utcnow()}
    await db["flashcards"].update_one({"_id": doc["_id"]}, {"$set": changes})
    return memory.public({**doc, **changes})


@router.post("/memory/flashcards/{card_id}/review")
async def review_card(card_id: str, body: CardReview, current_user: CurrentUser, db=Depends(get_database)):
    return await memory.review_card(db, current_user, card_id, body.result)


@router.delete("/memory/flashcards/{card_id}", status_code=204)
async def delete_card(card_id: str, current_user: CurrentUser, db=Depends(get_database)):
    await db["flashcards"].delete_one({"_id": oid(card_id), "user_id": _uid(current_user)})
