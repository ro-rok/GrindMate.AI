"""Numbers for the admin screen, and the companies a learner has solved from lately."""
from datetime import timedelta

from bson import ObjectId
from fastapi import APIRouter, Depends, Query

from ..auth import AdminUser, CurrentUser
from ..core.clock import aware, utcnow
from ..db import get_database

router = APIRouter(prefix="/analytics", tags=["analytics"])


def format_time(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m {seconds % 60}s"
    return f"{seconds // 3600}h {seconds % 3600 // 60}m"


@router.get("/admin/dashboard")
async def dashboard(admin: AdminUser, db=Depends(get_database)):
    now = utcnow()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    top = await db["user_questions"].aggregate([
        {"$match": {"solved": True}},
        {"$group": {"_id": "$user_id", "solved": {"$sum": 1}, "seconds": {"$sum": "$time_spent_seconds"}}},
        {"$sort": {"solved": -1}}, {"$limit": 10},
    ]).to_list(length=10)
    emails = {u["_id"]: u["email"] async for u in db["users"].find({"_id": {"$in": [t["_id"] for t in top]}}, {"email": 1})}
    calls = await db["llm_usage"].count_documents({"at": {"$gte": today}})
    return {
        "total_users": await db["users"].count_documents({}),
        "total_questions_solved": await db["user_questions"].count_documents({"solved": True}),
        "total_tutor_sessions": await db["tutor_sessions"].count_documents({}),
        "total_api_requests_today": calls,
        "active_users_today": len(await db["user_questions"].distinct("user_id", {"updated_at": {"$gte": today}})),
        "top_users": [{"email": emails.get(t["_id"], "[deleted account]"), "questions_solved": t["solved"],
                       "total_time_seconds": t["seconds"], "total_time_formatted": format_time(t["seconds"] or 0)} for t in top],
        "model_outcomes_7_days": {r["_id"]: r["n"] for r in await db["llm_usage"].aggregate([
            {"$match": {"at": {"$gte": now - timedelta(days=7)}}}, {"$group": {"_id": "$outcome", "n": {"$sum": 1}}}]).to_list(length=20)},
    }


@router.get("/user/recent-solved-companies")
async def recent_companies(current_user: CurrentUser, limit: int = Query(default=5, ge=1, le=20), db=Depends(get_database)):
    """A solved problem counts for every company that lists it."""
    rows = await db["user_questions"].find(
        {"user_id": ObjectId(str(current_user.id)), "solved": True}, {"question_id": 1, "solved_at": 1}).to_list(length=None)
    solved_at = {r["question_id"]: aware(r.get("solved_at")) for r in rows if r.get("solved_at")}
    companies: dict = {}
    async for a in db["associations"].find({"problem_id": {"$in": list(solved_at)}, "active": True}, {"company_id": 1, "problem_id": 1}):
        entry = companies.setdefault(a["company_id"], {})
        entry[a["problem_id"]] = solved_at[a["problem_id"]]
    # Most recent first; among equals, the company you have solved most of.
    ranked = sorted(companies.items(), key=lambda kv: (max(kv[1].values()), len(kv[1])), reverse=True)[:limit]
    out = []
    for company_id, solved in ranked:
        company = await db["companies"].find_one({"_id": company_id})
        if company:
            out.append({"company_id": str(company_id), "company_name": company.get("name", "Unknown"),
                        "company_slug": company.get("slug"), "questions_solved": len(solved), "last_solved_at": max(solved.values()),
                        "total_questions": len(await db["associations"].distinct("problem_id", {"company_id": company_id, "active": True}))})
    return out
