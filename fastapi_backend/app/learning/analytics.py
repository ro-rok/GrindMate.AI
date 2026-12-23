"""Counts taken straight from the learner's records. No scores are invented here."""
from datetime import datetime, time

from bson import ObjectId

from ..catalog import store
from ..core.clock import aware, utcnow, zone
from ..llm import quota
from ..models.question import topics_to_text
from . import progress


def _topics(problem: dict) -> list[str]:
    return [t.strip() for t in (topics_to_text(problem.get("topics")) or "").split(",") if t.strip()]


async def summary(db, user) -> dict:
    user_id = ObjectId(str(user.id))
    rows = await db["user_questions"].find({"user_id": user_id}).to_list(length=None)
    attempts = await db["attempts"].find({"user_id": user_id, "status": "closed", "retracted": False}).to_list(length=None)
    problems = await store.problems_by_id(db, {r["question_id"] for r in rows} | {a["question_id"] for a in attempts})
    solved = [r for r in rows if r.get("solved") and r["question_id"] in problems]

    by_difficulty = {"EASY": 0, "MEDIUM": 0, "HARD": 0}
    patterns: dict[str, int] = {}
    for row in solved:
        problem = problems[row["question_id"]]
        by_difficulty[problem.get("difficulty", "MEDIUM")] = by_difficulty.get(problem.get("difficulty", "MEDIUM"), 0) + 1
        for name in problem.get("patterns") or []:
            patterns[name] = patterns.get(name, 0) + 1
    totals: dict[str, int] = {}
    if patterns:
        async for p in db["problems"].find({"patterns": {"$in": list(patterns)}}, {"patterns": 1}):
            for name in p.get("patterns") or []:
                totals[name] = totals.get(name, 0) + 1

    # A topic is listed once at least three problems in it were worked on and under half got solved.
    worked: dict[str, set] = {}
    done: dict[str, set] = {}
    solved_ids = {r["question_id"] for r in solved}
    for problem_id in {r["question_id"] for r in rows} | {a["question_id"] for a in attempts}:
        for topic in _topics(problems.get(problem_id, {})):
            worked.setdefault(topic, set()).add(problem_id)
            if problem_id in solved_ids:
                done.setdefault(topic, set()).add(problem_id)
    weak = [{"topic": t, "attempts": len(ids), "solved": len(done.get(t, ())), "solve_rate": len(done.get(t, ())) / len(ids)}
            for t, ids in worked.items() if len(ids) >= 3 and len(done.get(t, ())) / len(ids) < 0.5]
    weak.sort(key=lambda x: (x["solve_rate"], -x["attempts"]))

    # "Today" is the learner's day, not the server's.
    day_start = datetime.combine(utcnow().astimezone(zone(user.timezone)).date(), time.min, tzinfo=zone(user.timezone))
    solved_today = sum(1 for r in solved if r.get("solved_at") and aware(r["solved_at"]) >= day_start)
    seconds_today = sum(a.get("seconds", 0) for a in attempts if aware(a["ended_at"]) >= day_start)
    last_ten = sorted(rows, key=lambda r: str(r.get("updated_at")), reverse=True)[:10]

    recent = max((r for r in rows if r.get("last_attempt_at") and r["question_id"] in problems),
                 key=lambda r: aware(r["last_attempt_at"]), default=None)
    streak = await progress.streak(db, user)
    budget = await quota.budget(db, str(user.id), user.timezone)
    return {
        "streak": {"current": streak["current_streak"], "longest": streak["longest_streak"], "last_solve_date": streak["last_solve_date"]},
        "solve_stats": {"total_solved": len(solved), "by_difficulty": by_difficulty,
                        "solve_rate_last_10": sum(1 for r in last_ten if r.get("solved")) / len(last_ten) if last_ten else 0,
                        "solved_today": solved_today, "time_spent_today_seconds": seconds_today},
        "weak_topics": weak,
        "pattern_distribution": {n: {"solved": c, "total": totals.get(n, c)} for n, c in patterns.items()},
        "rate_budget": {"tokens_remaining": budget["tokens_remaining"], "requests_remaining": budget["requests_remaining"],
                        "reset_at": budget["reset_at"], "byok_enabled": bool(user.llm_keys or user.byok_groq_key)},
        "recent_question": recent and {
            "question_id": str(recent["question_id"]), "title": problems[recent["question_id"]]["title"], "company": None,
            "difficulty": problems[recent["question_id"]]["difficulty"], "last_active": aware(recent["last_attempt_at"])},
    }
