"""
A preparation report: what was measured, then suggestions that follow from it by stated rules.
No score, and no estimate of passing an interview.
"""
from datetime import timedelta

from bson import ObjectId

from ..core.clock import local_date, utcnow
from . import map as knowledge_map


async def report(db, user, days: int) -> dict:
    uid = ObjectId(str(user.id))
    since = utcnow() - timedelta(days=days)
    attempts = [a for a in await knowledge_map.finished_attempts(db, user.id) if a["ended_at"] >= since]
    outcomes = {k: 0 for k in ("solved_independent", "solved_assisted", "stuck", "abandoned")}
    levels = {str(i): 0 for i in range(7)}
    for a in attempts:
        outcomes[a["outcome"]] = outcomes.get(a["outcome"], 0) + 1
        levels[str(a.get("max_level", 0))] += 1
    nodes = (await knowledge_map.knowledge(db, user.id))["nodes"]
    today = local_date(utcnow(), user.timezone).isoformat()
    due = await db["review_items"].count_documents({"user_id": uid, "due_on": {"$lte": today}})
    interviews = await db["interviews"].find({"user_id": uid, "created_at": {"$gte": since}}).to_list(length=200)
    measured = {
        "period_days": days, "attempts": len(attempts), "distinct_problems": len({a["question_id"] for a in attempts}),
        "outcomes": outcomes, "highest_help_level_used": levels, "seconds_recorded": sum(a.get("seconds", 0) for a in attempts),
        "active_days": len({local_date(a["ended_at"], user.timezone) for a in attempts}),
        "revisions_due_now": due, "interviews_completed": sum(i["status"] == "completed" for i in interviews),
        "topics": {state: [n["title"] for n in nodes if n["state"] == state]
                   for state in ("independent", "practising", "needs_help", "unassessed")},
    }
    suggestions = []
    if due:
        suggestions.append({"text": f"Start with the {due} revision{'s' if due != 1 else ''} that are due.", "because": "They are scheduled for today or earlier."})
    if measured["topics"]["needs_help"]:
        suggestions.append({"text": f"Practise {measured['topics']['needs_help'][0].lower()} next.", "because": "Recent attempts there needed solution help or ended unfinished."})
    if attempts and outcomes["solved_assisted"] > outcomes["solved_independent"]:
        suggestions.append({"text": "Re-solve a recent problem without opening hints.", "because": "More solves used help than not in this period."})
    if attempts and not measured["interviews_completed"]:
        suggestions.append({"text": "Try one timed interview.", "because": "None was completed in this period."})
    if not attempts:
        suggestions.append({"text": "Solve or attempt one problem.", "because": "Nothing was recorded in this period, so there is nothing to judge yet."})
    return {"measured": measured, "suggestions": suggestions,
            "note": "Measured figures come from your recorded attempts. Suggestions follow simple rules and are not predictions."}
