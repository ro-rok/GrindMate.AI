"""Hint feedback from learners, and the admin's review queue and model comparison."""
from datetime import timedelta
from typing import Literal

from bson import ObjectId
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..auth import AdminUser, CurrentUser
from ..catalog import store
from ..core.clock import aware, utcnow
from ..core.errors import AppError, oid
from ..db import get_database
from ..evals import run as evals
from ..llm import providers, registry
from ..llm import service as llm
from ..services import throttle

router = APIRouter(tags=["quality"])


class Feedback(BaseModel):
    kind: Literal["incorrect", "excessive", "irrelevant", "confusing"]
    note: str = Field(default="", max_length=500)


class Decision(BaseModel):
    status: Literal["open", "confirmed", "dismissed", "fixed"]


class Choice(BaseModel):
    provider: str = Field(max_length=20)
    model: str = Field(max_length=80)
    effort: str | None = Field(default=None, max_length=10)


class Comparison(BaseModel):
    problem_id: str = Field(max_length=80)
    level: int = Field(ge=1, le=6)
    injection: bool = False
    models: list[Choice] = Field(min_length=1, max_length=4)
    confirm_cost: bool = False


@router.post("/questions/{question_ref}/hints/{level}/feedback", status_code=201)
async def give_feedback(question_ref: str, level: int, body: Feedback, current_user: CurrentUser, db=Depends(get_database)):
    problem = await store.require_problem(db, question_ref)
    user_id = ObjectId(str(current_user.id))
    unlock = await db["hint_unlocks"].find_one({"user_id": user_id, "question_id": problem["_id"], "hint_level": level})
    if not unlock:
        raise AppError(404, "Open that hint before rating it.")
    meta = unlock.get("meta") or {}
    now = utcnow()
    # Only what is needed to reproduce it: no code, notes or conversation.
    await db["hint_feedback"].update_one(
        {"user_id": user_id, "question_id": problem["_id"], "level": level},
        {"$set": {"kind": body.kind, "note": body.note, "hint": unlock.get("content", "")[:4000], "model": meta.get("model"),
                  "provider": meta.get("provider"), "effort": meta.get("effort"), "prompt_version": meta.get("prompt_version"),
                  "status": "open", "updated_at": now},
         "$setOnInsert": {"created_at": now}}, upsert=True)
    return {"recorded": True}


@router.get("/api/admin/feedback")
async def queue(admin: AdminUser, status: str = "open", db=Depends(get_database)):
    rows = await db["hint_feedback"].find({"status": status}).sort("created_at", -1).limit(200).to_list(length=200)
    problems = await store.problems_by_id(db, {r["question_id"] for r in rows})
    return {"feedback": [{"id": str(r["_id"]), "title": problems.get(r["question_id"], {}).get("title"), "level": r["level"],
                          **{k: r.get(k) for k in ("kind", "note", "hint", "model", "provider", "effort", "prompt_version", "status")},
                          "at": aware(r["created_at"]).isoformat()} for r in rows]}


@router.patch("/api/admin/feedback/{feedback_id}")
async def decide(feedback_id: str, body: Decision, admin: AdminUser, db=Depends(get_database)):
    result = await db["hint_feedback"].update_one({"_id": oid(feedback_id)}, {"$set": {"status": body.status}})
    if not result.matched_count:
        raise AppError(404, "Not found")
    return {"status": body.status}


@router.get("/api/admin/evals/benchmark")
async def benchmark(admin: AdminUser):
    data = evals.load_benchmark()
    return {"version": data["version"], "provenance": data["provenance"],
            "problems": [{k: p[k] for k in ("id", "title", "difficulty")} for p in data["problems"]],
            "models": registry.public_models()}


@router.post("/api/admin/evals/compare")
async def compare(body: Comparison, admin: AdminUser, db=Depends(get_database)):
    """The same prompt to up to four models, on the admin's own keys or the shared free one. Stored for review."""
    await throttle.hit(db, "eval_compare", str(admin.id), limit=20, window_seconds=3600)
    data = evals.load_benchmark()
    problem = next((p for p in data["problems"] if p["id"] == body.problem_id), None)
    if not problem:
        raise AppError(404, "Unknown benchmark problem")
    selections = [llm.resolve(admin, c.provider, c.model, c.effort) for c in body.models]
    if any(s.own for s in selections) and not body.confirm_cost:
        raise AppError(400, "This uses your own keys and the provider will bill you. Confirm to run it.", code="confirm_cost")
    system, messages, context = evals.build_prompt(problem, body.level, "injection" if body.injection else "hint")
    results = []
    for selection in selections:
        entry = {"provider": selection.model.provider, "model": selection.model.id, "effort": selection.effort}
        try:
            result, meta = await llm.generate(db, admin, system=system, messages=messages, purpose="eval", selection=selection)
        except (AppError, providers.ProviderError) as exc:
            results.append({**entry, "error": getattr(exc, "message", "failed")})
            continue
        results.append({**entry, "reply": result.text, "checks": evals.score(problem, body.level, result.text, context),
                        "latency_ms": meta["latency_ms"], "input_tokens": result.input_tokens, "output_tokens": result.output_tokens,
                        "estimated_cost_usd": registry.estimate_cost(selection.model, result.input_tokens, result.output_tokens)})
    record = {"admin_id": str(admin.id), "problem_id": body.problem_id, "level": body.level, "injection": body.injection,
              "benchmark_version": data["version"], "results": results, "created_at": utcnow(),
              "expires_at": utcnow() + timedelta(days=180)}
    record["_id"] = (await db["eval_runs"].insert_one(record)).inserted_id
    return {"id": str(record["_id"]), "results": results, "note": "Automated rule checks only; judge quality by reading the replies."}
