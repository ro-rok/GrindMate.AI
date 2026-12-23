"""Problems: company lists, one problem, its text, random picks, and marking it solved."""
import random

from bson import ObjectId
from fastapi import APIRouter, Depends, Query, Request

from ..auth import CurrentUser, OptionalCurrentUser
from ..catalog import content, store
from ..core.errors import AppError
from ..db import get_database
from ..learning import progress
from ..models.question import topics_to_text

router = APIRouter(tags=["questions"])
DIFFICULTY_ORDER = {"EASY": 0, "MEDIUM": 1, "HARD": 2}


async def _rows(db, company_ref: str, user, **filters) -> list[dict]:
    company = await store.require_company(db, company_ref)
    rows = await store.company_rows(db, company["_id"], **filters)
    solved = await store.solved_ids(db, user.id if user else None)
    for row in rows:
        row["solved"] = row["id"] in solved
    return rows


def _month_filter(rows: list[dict], update: str | None) -> list[dict]:
    """`update` is like "Jan 25": the month the list row last changed."""
    months = "jan feb mar apr may jun jul aug sep oct nov dec".split()
    parts = (update or "").lower().split()
    if len(parts) != 2 or parts[0][:3] not in months or not parts[1].isdigit():
        return rows
    year, month = 2000 + int(parts[1]) % 100, months.index(parts[0][:3]) + 1
    return [r for r in rows if r["updated_at"] and (r["updated_at"].year, r["updated_at"].month) == (year, month)]


@router.get("/companies/{company_identifier}/questions.json")
async def list_all(company_identifier: str, current_user: OptionalCurrentUser, timeframe: str | None = None,
                   difficulty: str | None = None, topics: str | None = None, db=Depends(get_database)):
    return await _rows(db, company_identifier, current_user, timeframe=timeframe, difficulty=difficulty, topics=topics)


@router.get("/companies/{company_identifier}/questions")
async def list_page(company_identifier: str, current_user: OptionalCurrentUser, timeframe: str | None = None,
                    difficulty: str | None = None, topics: str | None = None, patterns: str | None = None,
                    q: str | None = Query(default=None, max_length=100), sort: str = "priority",
                    cursor: str | None = None, limit: int = Query(default=50, ge=1, le=100), db=Depends(get_database)):
    offset = 0
    if cursor:
        if not (cursor.isascii() and cursor.isdigit() and len(cursor) < 10):
            raise AppError(400, "Invalid cursor")
        offset = int(cursor)
    rows = await _rows(db, company_identifier, current_user, timeframe=timeframe, difficulty=difficulty,
                       topics=topics, patterns=patterns, q=q)
    if sort == "title":
        rows.sort(key=lambda r: (r["title"], r["id"], r["timeframe"] or ""))
    elif sort == "difficulty":
        rows.sort(key=lambda r: (DIFFICULTY_ORDER.get(r["difficulty"], 1), r["title"], r["timeframe"] or ""))
    elif sort == "recency":
        rows.sort(key=lambda r: (str(r["updated_at"]), r["id"]), reverse=True)
    page = rows[offset:offset + limit]
    more = offset + limit < len(rows)
    return {"questions": page, "next_cursor": str(offset + limit) if more else None, "has_more": more, "total_count": len(rows)}


@router.get("/companies/{company_identifier}/questions/random")
@router.get("/companies/{company_identifier}/questions/random.json")
async def random_for_company(company_identifier: str, current_user: CurrentUser, timeframe: str = "30_days",
                             difficulty: str | None = None, topics: str | None = None, patterns: str | None = None,
                             update: str | None = None, db=Depends(get_database)):
    rows = await _rows(db, company_identifier, current_user, timeframe=timeframe, difficulty=difficulty,
                       topics=topics, patterns=patterns)
    open_rows = [r for r in _month_filter(rows, update) if not r["solved"]]
    if not open_rows:
        raise AppError(404, "No unsolved questions match these filters")
    picked = random.choices(open_rows, weights=[max(r["frequency"], 1) for r in open_rows])[0]
    reason = "Picked at random from your unsolved matches; problems reported more often come up more."
    return {**picked, "priority_score": picked["frequency"], "reason": reason}


@router.get("/questions/random/smart")
async def random_smart(current_user: CurrentUser, include_solved: bool = False, db=Depends(get_database)):
    """A problem from the companies you have been practising, falling back to the whole catalog."""
    user_id = ObjectId(str(current_user.id))
    recent = [r["question_id"] async for r in db["user_questions"].find({"user_id": user_id}, {"question_id": 1})
              .sort("updated_at", -1).limit(5)]
    company_ids = {a["company_id"] async for a in db["associations"].find({"problem_id": {"$in": recent}, "active": True})}
    solved = set() if include_solved else await store.solved_ids(db, current_user.id)
    query = {"active": True, **({"company_id": {"$in": list(company_ids)}} if company_ids else {})}
    weights: dict = {}
    async for a in db["associations"].find(query, {"problem_id": 1, "frequency": 1}):
        if str(a["problem_id"]) not in solved and a["problem_id"] not in recent:
            weights[a["problem_id"]] = max(weights.get(a["problem_id"], 1), a.get("frequency") or 1)
    if not weights:
        raise AppError(404, "No questions available")
    problem_id = random.choices(list(weights), weights=list(weights.values()))[0]
    problem = await db["problems"].find_one({"_id": problem_id})
    names = [c["name"] async for a in db["associations"].find({"problem_id": problem_id, "active": True}).limit(20)
             if (c := await db["companies"].find_one({"_id": a["company_id"]}))]
    return {
        "question_id": str(problem_id), "title": problem["title"], "difficulty": problem["difficulty"], "link": problem["link"],
        "company_tags": sorted(set(names))[:5], "topic_tags": (topics_to_text(problem.get("topics")) or "").split(", ")[:5],
        "selection_reason": "Unsolved, from companies you have practised" if company_ids else "Unsolved, from the whole catalog",
        "priority_score": weights[problem_id], "frequency": int(weights[problem_id]),
    }


@router.get("/questions/{question_ref}")
async def get_question(question_ref: str, current_user: OptionalCurrentUser, db=Depends(get_database)):
    problem = await store.require_problem(db, question_ref)
    links = [a async for a in db["associations"].find({"problem_id": problem["_id"], "active": True})]
    companies = {c["_id"]: c async for c in db["companies"].find({"_id": {"$in": [a["company_id"] for a in links]}})}
    best = max(links, key=lambda a: a.get("frequency") or 0, default=None)
    solved = str(problem["_id"]) in await store.solved_ids(db, current_user.id if current_user else None)
    return {
        **store.row_of(problem, best),
        "solved": solved,
        "company_name": companies.get(best["company_id"], {}).get("name") if best else None,
        "companies": sorted({(companies[a["company_id"]]["name"], companies[a["company_id"]].get("slug"))
                             for a in links if a["company_id"] in companies}),
        "content": None,
        "hints": [],
    }


@router.get("/questions/{question_ref}/leetcode-content")
async def leetcode_content(question_ref: str, db=Depends(get_database)):
    problem = await content.ensure_content(db, await store.require_problem(db, question_ref))
    html = problem.get("leetcode_content") or problem.get("statement_html")
    if not html:
        raise AppError(404, "The problem text is not available here. Open it on LeetCode.")
    return {"questionId": problem.get("leetcode_question_id"), "title": problem["title"], "content": html,
            "difficulty": problem["difficulty"], "exampleTestcases": problem.get("leetcode_example_testcases"),
            "codeSnippets": problem.get("leetcode_code_snippets") or problem.get("code_snippets") or [], "cached": True}


async def _body(request: Request) -> dict:
    try:
        data = await request.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


@router.post("/questions/{question_ref}/solve")
@router.post("/questions/{question_ref}/solve.json")
@router.post("/companies/{company_identifier}/questions/{question_ref}/solve")
async def solve(question_ref: str, request: Request, current_user: CurrentUser, db=Depends(get_database)):
    # The learner is always the signed-in user; any user_id in the request is ignored.
    problem = await store.require_problem(db, question_ref)
    body = await _body(request)
    before = await progress.streak(db, current_user)
    attempt = await progress.mark_solved(db, current_user, problem, body.get("time_spent_seconds"), body.get("client_key"))
    after = await progress.streak(db, current_user)
    new = after["current_streak"]
    return {"solved": True, "question_id": str(problem["_id"]), "outcome": attempt.get("outcome"),
            "review_due_on": attempt.get("review_due_on"), "streak_updated": new != before["current_streak"],
            "new_streak": new, "milestone_reached": new if new != before["current_streak"] and new in (7, 30, 100) else None}


@router.delete("/questions/{question_ref}/solve")
@router.delete("/questions/{question_ref}/solve.json")
@router.delete("/companies/{company_identifier}/questions/{question_ref}/solve")
async def unsolve(question_ref: str, current_user: CurrentUser, db=Depends(get_database)):
    problem = await store.require_problem(db, question_ref)
    if not await db["user_questions"].find_one({"user_id": ObjectId(str(current_user.id)), "question_id": problem["_id"]}):
        raise AppError(404, "You have not marked this question solved.")
    await progress.unsolve(db, current_user, problem)
    return {"solved": False, "question_id": str(problem["_id"])}
