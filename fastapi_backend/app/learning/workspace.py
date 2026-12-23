"""
What a learner is writing for one problem: draft code, notes, plan, approach and reflection.

One document per learner and problem with a version number. A save names the version it was
based on; if another tab or device saved in between, the save is refused and both copies are
returned so the learner chooses. Nothing is overwritten silently.

Code is kept only as this one current draft, plus the snapshots the learner asks to keep.
"""
import difflib
from datetime import timedelta

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from ..config import get_settings
from ..core.clock import aware, utcnow
from ..core.errors import AppError, oid
from . import progress

LIMITS = {"code": 20_000, "language": 20, "notes": 8000, "plan": 4000, "approach_initial": 2000,
          "approach_revised": 2000, "approach_final": 2000, "reflection": 4000}
MAX_SNAPSHOTS = 30


def _key(user_id, problem_id: ObjectId) -> dict:
    return {"user_id": ObjectId(str(user_id)), "question_id": problem_id}


def public(doc: dict | None, problem_id: ObjectId) -> dict:
    doc = doc or {}
    out = {"question_id": str(problem_id), "version": doc.get("version", 0),
           "updated_at": aware(doc["updated_at"]).isoformat() if doc.get("updated_at") else None}
    out.update({field: doc.get(field, "") for field in LIMITS})
    return out


async def load(db, user_id, problem_id: ObjectId) -> dict:
    return public(await db["workspaces"].find_one(_key(user_id, problem_id)), problem_id)


async def save(db, user_id, problem_id: ObjectId, base_version: int, fields: dict) -> dict:
    changes = {}
    for name, value in fields.items():
        if name not in LIMITS or value is None:
            continue
        if len(value) > LIMITS[name]:
            raise AppError(400, f"{name.replace('_', ' ').capitalize()} is over {LIMITS[name]} characters.",
                           code="too_long", extra={"invalid_fields": [name]})
        changes[name] = value
    key = _key(user_id, problem_id)
    before = await db["workspaces"].find_one(key) or {}
    # The first idea is kept as it was written, so it can be compared with where the learner ended up.
    if before.get("approach_initial"):
        changes.pop("approach_initial", None)
    if before.get("version", 0) == base_version and all(before.get(k, "") == v for k, v in changes.items()):
        return public(before, problem_id)

    changes["updated_at"] = utcnow()
    try:
        if base_version == 0 and not before:
            doc = {**key, **changes, "version": 1, "created_at": changes["updated_at"]}
            await db["workspaces"].insert_one(doc)
        else:
            doc = await db["workspaces"].find_one_and_update(
                {**key, "version": base_version}, {"$set": changes, "$inc": {"version": 1}}, return_document=ReturnDocument.AFTER)
    except DuplicateKeyError:
        doc = None
    if not doc:
        current = await load(db, user_id, problem_id)
        raise AppError(409, "This was changed somewhere else. Choose which copy to keep.", code="version_conflict",
                       extra={"current": current})

    for name, kind in (("plan", "plan"), ("approach_initial", "approach_initial"),
                       ("approach_revised", "approach_revised"), ("approach_final", "approach_final")):
        if doc.get(name) and doc.get(name) != before.get(name):
            attempt = await progress.open_attempt(db, user_id, problem_id)
            await progress.event(db, user_id, problem_id, kind, {"text": doc[name]}, attempt["_id"])
    return public(doc, problem_id)


# ---- snapshots: versions of a solution the learner chose to keep ----

def snapshot_public(doc: dict) -> dict:
    return {"id": str(doc["_id"]), "label": doc.get("label", ""), "language": doc.get("language", ""), "code": doc.get("code", ""),
            "explanation": doc.get("explanation", ""), "time_complexity": doc.get("time_complexity", ""),
            "space_complexity": doc.get("space_complexity", ""), "help_level": doc.get("help_level", 0),
            "external_result": doc.get("external_result", "not_run"), "at": aware(doc["at"]).isoformat()}


async def add_snapshot(db, user_id, problem_id: ObjectId, data: dict) -> dict:
    attempt = await progress.open_attempt(db, user_id, problem_id)
    now = utcnow()
    doc = {**_key(user_id, problem_id), **data, "attempt_id": attempt["_id"], "help_level": attempt.get("max_level", 0),
           "at": now, "expires_at": now + timedelta(days=get_settings().snapshot_retention_days)}
    doc["_id"] = (await db["code_snapshots"].insert_one(doc)).inserted_id
    old = await db["code_snapshots"].find(_key(user_id, problem_id), {"_id": 1}).sort("at", -1).skip(MAX_SNAPSHOTS).to_list(length=100)
    if old:
        await db["code_snapshots"].delete_many({"_id": {"$in": [d["_id"] for d in old]}})
    await progress.event(db, user_id, problem_id, "snapshot",
                         {"snapshot_id": str(doc["_id"]), "label": doc.get("label", "")}, attempt["_id"])
    return snapshot_public(doc)


async def snapshots(db, user_id, problem_id: ObjectId) -> list[dict]:
    rows = await db["code_snapshots"].find(_key(user_id, problem_id)).sort("at", 1).to_list(length=MAX_SNAPSHOTS)
    return [snapshot_public(r) for r in rows]


async def compare(db, user_id, first: str, second: str) -> dict:
    """What changed between two of the learner's own snapshots. Complexity is what they claimed."""
    docs = []
    for ref in (first, second):
        doc = await db["code_snapshots"].find_one({"_id": oid(ref, "snapshot id"), "user_id": ObjectId(str(user_id))})
        if not doc:
            raise AppError(404, "Snapshot not found")
        docs.append(doc)
    a, b = docs
    if a["question_id"] != b["question_id"]:
        raise AppError(400, "Compare two snapshots of the same problem.")
    diff = lambda field: "\n".join(difflib.unified_diff(
        (a.get(field) or "").splitlines(), (b.get(field) or "").splitlines(), "before", "after", lineterm=""))
    return {"before": snapshot_public(a), "after": snapshot_public(b), "code_diff": diff("code"),
            "explanation_diff": diff("explanation"),
            "note": "Complexity and reasoning are as you wrote them. GrindMate has not run or verified either version."}


# ---- the timeline ----

async def timeline(db, user_id, problem_id: ObjectId) -> dict:
    """Only recorded events, in the order they happened."""
    key = _key(user_id, problem_id)
    events = await db["session_events"].find(key).sort([("at", 1), ("_id", 1)]).to_list(length=500)
    attempts = await db["attempts"].find(key).sort("started_at", 1).to_list(length=100)
    return {
        "events": [{"id": str(e["_id"]), "kind": e["kind"], "data": e.get("data", {}), "at": aware(e["at"]).isoformat(),
                    "attempt_id": str(e["attempt_id"]) if e.get("attempt_id") else None} for e in events],
        "attempts": [attempt_public(a) for a in attempts],
    }


def attempt_public(a: dict) -> dict:
    return {"id": str(a["_id"]), "question_id": str(a["question_id"]), "status": a.get("status"), "outcome": a.get("outcome"),
            "max_level": a.get("max_level", 0), "tutor_used": bool(a.get("tutor_used")), "seconds": a.get("seconds", 0),
            "retracted": bool(a.get("retracted")), "review_due_on": a.get("review_due_on"),
            "started_at": aware(a["started_at"]).isoformat() if a.get("started_at") else None,
            "ended_at": aware(a["ended_at"]).isoformat() if a.get("ended_at") else None}
