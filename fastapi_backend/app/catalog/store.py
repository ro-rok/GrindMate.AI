"""Reading the catalog: problems, companies and the lists that connect them."""
import re

from bson import ObjectId

from ..core.clock import utcnow
from ..core.errors import AppError
from ..models.question import topics_to_text
from . import imports
from .identity import company_slug


async def find_problem(db, ref: str) -> dict | None:
    """A canonical id, an id from before the catalog was unified, or a slug."""
    ref = str(ref)
    if ObjectId.is_valid(ref):
        oid = ObjectId(ref)
        return await db["problems"].find_one({"_id": oid}) or await db["problems"].find_one({"legacy_question_ids": oid})
    return await db["problems"].find_one({"slug": ref.lower()[:200]})


async def require_problem(db, ref: str) -> dict:
    problem = await find_problem(db, ref)
    if not problem:
        raise AppError(404, "Question not found")
    return problem


async def find_company(db, ref: str) -> dict | None:
    if ObjectId.is_valid(ref):
        found = await db["companies"].find_one({"_id": ObjectId(ref)})
        if found:
            return found
    return (await db["companies"].find_one({"slug": ref})
            or await db["companies"].find_one({"name": {"$regex": f"^{re.escape(ref)}$", "$options": "i"}})
            or await db["companies"].find_one({"slug": company_slug(ref)}))


async def require_company(db, ref: str) -> dict:
    company = await find_company(db, ref)
    if not company:
        raise AppError(404, "Company not found")
    return company


def row_of(problem: dict, link: dict | None = None, *, latest=None, companies: int = 0) -> dict:
    """What the web app receives. `id` is the canonical problem, so progress is shared across companies."""
    link = link or {}
    return {
        "id": str(problem["_id"]),
        "title": problem.get("title", ""),
        "titleSlug": problem.get("slug"),
        "link": problem.get("link", ""),
        "difficulty": problem.get("difficulty", "MEDIUM"),
        "topics": topics_to_text(problem.get("topics")) or "",
        "patterns": problem.get("patterns") or [],
        "removed": bool(problem.get("removed")),
        "frequency": link.get("frequency") or 0,
        "acceptance_rate": link.get("acceptance_rate") or 0,
        "timeframe": link.get("timeframe"),
        "company_id": str(link["company_id"]) if link.get("company_id") else None,
        "source": problem.get("source", "import"),
        "updated_at": link.get("updated_at") or problem.get("updated_at"),
        "added_at": link.get("created_at"),
        "new": latest is not None and link.get("new_in") == latest,
        "companies": companies,  # how many companies list this problem
    }


async def problems_by_id(db, ids) -> dict:
    ids = list(ids)
    if not ids:
        return {}
    return {p["_id"]: p async for p in db["problems"].find({"_id": {"$in": ids}}, {"statement_html": 0, "code_snippets": 0})}


async def company_rows(db, company_id: ObjectId, *, timeframe=None, difficulty=None, topics=None, patterns=None, q=None) -> list[dict]:
    query: dict = {"company_id": company_id, "active": True}
    if timeframe:
        query["timeframe"] = timeframe
    links = [a async for a in db["associations"].find(query)]
    problems = await problems_by_id(db, {a["problem_id"] for a in links})
    wanted_topics = [t.strip().lower() for t in (topics or "").split(",") if t.strip()]
    wanted_patterns = {p.strip() for p in (patterns or "").split(",") if p.strip()}
    live = await imports.current(db)
    latest = live["_id"] if live else None
    counts = await company_counts(db, list(problems))
    rows = []
    for a in links:
        p = problems.get(a["problem_id"])
        if not p or p.get("removed"):
            continue
        row = row_of(p, a, latest=latest, companies=counts.get(p["_id"], 0))
        if difficulty and row["difficulty"] != difficulty.upper():
            continue
        if wanted_topics and not any(t in row["topics"].lower() for t in wanted_topics):
            continue
        if wanted_patterns and not wanted_patterns & set(row["patterns"]):
            continue
        if q and q.lower() not in row["title"].lower() and q.lower() not in row["topics"].lower():
            continue
        rows.append(row)
    rows.sort(key=lambda r: (-r["frequency"], r["title"], r["timeframe"] or ""))
    return rows


async def company_counts(db, problem_ids: list) -> dict:
    pipeline = [{"$match": {"problem_id": {"$in": problem_ids}, "active": True}},
                {"$group": {"_id": "$problem_id", "companies": {"$addToSet": "$company_id"}}}]
    return {d["_id"]: len(d["companies"]) async for d in db["associations"].aggregate(pipeline)}


async def solved_ids(db, user_id) -> set[str]:
    if not user_id:
        return set()
    cursor = db["user_questions"].find({"user_id": ObjectId(str(user_id)), "solved": True}, {"question_id": 1})
    return {str(d["question_id"]) async for d in cursor}


def touch(doc: dict) -> dict:
    doc["updated_at"] = utcnow()
    return doc
