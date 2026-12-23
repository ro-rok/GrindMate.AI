"""
Preparing for particular companies, and today's plan. Rankings are explained, and company
frequencies are only ever compared within one company's own list: they come from different
reports and do not add up to a probability.
"""
from datetime import date

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from ..catalog import store
from ..core.clock import local_date, utcnow
from ..core.errors import AppError, oid
from . import map as knowledge_map

MAX_COMPANIES = 6
MINUTES = {"EASY": 20, "MEDIUM": 35, "HARD": 50}
NOTE = ("Ordered by how many of your companies list the problem, then by how high it sits in each company's own list. "
        "Frequencies from different companies are not added together and are not a probability of being asked.")


def percentiles(rows: list[dict]) -> dict[str, float]:
    """Each problem's place within one list: 1.0 is the top. Ties share a place."""
    values = sorted(r["frequency"] for r in rows)
    total, out = len(values), {}
    for r in rows:
        lower_or_equal = sum(1 for v in values if v <= r["frequency"])
        out[r["id"]] = max(out.get(r["id"], 0), lower_or_equal / total)
    return out


async def combined(db, user_id, refs: list[str], timeframe: str = "all_time", difficulty: str | None = None) -> dict:
    refs = list(dict.fromkeys(r.strip() for r in refs if r.strip()))
    if not 1 <= len(refs) <= MAX_COMPANIES:
        raise AppError(400, f"Choose between 1 and {MAX_COMPANIES} companies.", code="companies")
    solved = await store.solved_ids(db, user_id)
    companies, problems, lists = [], {}, {}
    for ref in refs:
        company = await store.require_company(db, ref)
        rows = await store.company_rows(db, company["_id"], timeframe=timeframe, difficulty=difficulty)
        place = percentiles(rows)
        name = company["name"]
        lists[name] = {r["id"] for r in rows}
        companies.append({"id": str(company["_id"]), "name": name, "slug": company.get("slug"), "total": len(lists[name]),
                          "solved": len(lists[name] & solved)})
        for r in rows:
            entry = problems.setdefault(r["id"], {**{k: r[k] for k in ("id", "title", "difficulty", "link", "topics", "titleSlug")},
                                                  "solved": r["id"] in solved, "listed_by": {}})
            entry["listed_by"][name] = {"company": name, "frequency": r["frequency"], "place": round(place[r["id"]], 3)}

    out = []
    for entry in problems.values():
        by = sorted(entry.pop("listed_by").values(), key=lambda c: -c["place"])
        best = by[0]
        mean = sum(c["place"] for c in by) / len(by)
        where = f"top {max(1, round((1 - best['place']) * 100) or 1)}% of {best['company']}’s list"
        entry.update(listed_by=by, coverage=len(by), rank_score=round(mean, 3),
                     why=f"Listed by {len(by)} of {len(companies)} chosen {'company' if len(companies) == 1 else 'companies'}; {where}.")
        out.append(entry)
    out.sort(key=lambda e: (-e["coverage"], -e["rank_score"], e["title"]))
    names = [c["name"] for c in companies]
    for c in companies:
        others = set().union(*[lists[n] for n in names if n != c["name"]]) if len(names) > 1 else set()
        c["only_here"] = len(lists[c["name"]] - others)
    overlap = [{"a": a, "b": b, "shared": len(lists[a] & lists[b])} for i, a in enumerate(names) for b in names[i + 1:]]
    return {"companies": companies, "overlap": overlap, "shared_by_all": len(set.intersection(*lists.values())),
            "problems": out, "timeframe": timeframe, "note": NOTE}


# ---- today's plan ----

async def _priority_rows(db, user_id, settings: dict) -> list[dict]:
    if not settings.get("companies"):
        return []
    try:
        data = await combined(db, user_id, settings["companies"], difficulty=settings.get("difficulty"))
    except AppError:
        return []  # a company that has since gone
    return [p for p in data["problems"] if not p["solved"]]


def _matches(problem: dict, settings: dict) -> bool:
    if problem.get("removed"):
        return False
    if settings.get("difficulty") and problem.get("difficulty") != settings["difficulty"]:
        return False
    wanted = set(settings.get("topics") or [])
    return not wanted or bool(wanted & knowledge_map.topics_of(problem))


async def _topic_pool(db, node: dict, settings: dict, exclude: set) -> dict | None:
    """The easiest problem of a map node that has not been tried."""
    pattern = "|".join(node["topics"]).replace("(", r"\(").replace(")", r"\)")
    rows = await db["problems"].find({"topics": {"$regex": pattern}, "removed": {"$ne": True}},
                                     {"title": 1, "difficulty": 1, "topics": 1, "removed": 1, "slug": 1}).limit(400).to_list(length=400)
    rows = [p for p in rows if str(p["_id"]) not in exclude and node["id"] in knowledge_map.nodes_of(p) and _matches(p, settings)]
    order = {"EASY": 0, "MEDIUM": 1, "HARD": 2}
    rows.sort(key=lambda p: (order.get(p.get("difficulty"), 1), p.get("title", "")))
    return rows[0] if rows else None


async def build(db, user, settings: dict, skip: set[str]) -> tuple[list[dict], int]:
    """(items that fit the time, how many due revisions did not fit)"""
    user_id = ObjectId(str(user.id))
    today = local_date(utcnow(), user.timezone)
    budget = settings.get("minutes") or 60
    interview = settings.get("interview_date")
    days_left = (date.fromisoformat(interview) - today).days if interview else None
    soon = days_left is not None and 0 <= days_left <= 14
    attempted = {str(a["question_id"]) for a in await knowledge_map.finished_attempts(db, user_id)}
    solved = await store.solved_ids(db, user_id)

    due = await db["review_items"].find({"user_id": user_id, "due_on": {"$lte": today.isoformat()}}).sort("due_on", 1).to_list(length=500)
    problems = await store.problems_by_id(db, {d["question_id"] for d in due})
    revisions = []
    for d in due:
        p = problems.get(d["question_id"])
        if p and str(p["_id"]) not in skip and _matches(p, settings):
            revisions.append({"question_id": str(p["_id"]), "kind": "revision", "title": p["title"], "difficulty": p.get("difficulty"),
                              "minutes": round(MINUTES.get(p.get("difficulty"), 35) * 0.6),
                              "reason": f"Due for revision. {d.get('reason', '')} Goal: {d.get('goal', '')}".strip()})

    taken = set(skip) | {r["question_id"] for r in revisions}
    company = []
    for p in (await _priority_rows(db, user_id, settings)):
        if p["id"] not in taken and (not settings.get("topics") or set(settings["topics"]) & set(map(str.strip, p["topics"].split(",")))):
            suffix = f" Your interview is in {days_left} day{'s' if days_left != 1 else ''}." if soon else ""
            company.append({"question_id": p["id"], "kind": "company", "title": p["title"], "difficulty": p["difficulty"],
                            "minutes": MINUTES.get(p["difficulty"], 35), "reason": p["why"] + suffix})
        if len(company) >= 20:
            break

    states = {n["id"]: n for n in (await knowledge_map.knowledge(db, user_id))["nodes"]}
    exclude = attempted | solved | taken
    weak, assess = [], []
    for node in states.values():
        if node["state"] == "needs_help" and len(weak) < 3:
            p = await _topic_pool(db, node, settings, exclude)
            if p:
                exclude.add(str(p["_id"]))
                weak.append({"question_id": str(p["_id"]), "kind": "weak_area", "title": p["title"], "difficulty": p.get("difficulty"),
                             "minutes": MINUTES.get(p.get("difficulty"), 35),
                             "reason": f"{node['title']}: recent attempts needed solution help, so here is another to practise on."})
    for node in states.values():
        ready = all(states[r]["state"] != "unassessed" for r in node["prerequisites"])
        if node["state"] == "unassessed" and ready:
            p = await _topic_pool(db, node, settings, exclude)
            if p:
                assess.append({"question_id": str(p["_id"]), "kind": "assessment", "title": p["title"], "difficulty": p.get("difficulty"),
                               "minutes": MINUTES.get(p.get("difficulty"), 35),
                               "reason": f"Not yet assessed: {node['title']}. One problem shows where you stand."})
                break

    items, used = [], 0

    def take(pool: list, limit: float) -> None:
        nonlocal used
        for item in list(pool):
            # The first item is offered even when it is longer than the time set aside.
            if used + item["minutes"] <= limit or not items:
                if any(i["question_id"] == item["question_id"] for i in items):
                    continue
                items.append({**item, "status": "todo"})
                pool.remove(item)
                used += item["minutes"]

    take(revisions, budget * 0.6)
    if soon:
        take(company, budget)
        take(weak, budget)
    else:
        take(weak, max(used, budget * 0.75))
        take(company, budget)
    take(assess, budget)
    take(revisions, budget)
    return items[:12], len(revisions)


async def queue(db, user, *, settings: dict | None = None, regenerate: bool = False) -> dict:
    user_id = ObjectId(str(user.id))
    today = local_date(utcnow(), user.timezone).isoformat()
    key = {"user_id": user_id, "date": today}
    row = await db["daily_queues"].find_one(key)
    saved = (user.learning_preferences or {}).get("prep") or {}
    if row is None or regenerate:
        settings = settings if settings is not None else (row or {}).get("settings") or saved
        keep = [i for i in (row or {}).get("items", []) if i["status"] == "done"]
        dismissed = [i for i in (row or {}).get("items", []) if i["status"] in ("removed", "postponed")]
        items, waiting = await build(db, user, settings, {i["question_id"] for i in keep + dismissed})
        changes = {"items": keep + items + dismissed, "settings": settings, "waiting": waiting, "updated_at": utcnow()}
        try:
            await db["daily_queues"].update_one(key, {"$set": changes}, upsert=True)
        except DuplicateKeyError:
            pass
        row = await db["daily_queues"].find_one(key)

    # Anything finished today counts as done, however it was opened.
    done = set()
    async for a in db["attempts"].find({"user_id": user_id, "status": "closed", "retracted": False}, {"question_id": 1, "ended_at": 1}):
        if local_date(a["ended_at"], user.timezone).isoformat() == today:
            done.add(str(a["question_id"]))
    items = [{**i, "status": "done" if i["question_id"] in done else i["status"]} for i in row["items"]]
    visible = [i for i in items if i["status"] in ("todo", "done")]
    return {"date": today, "settings": row.get("settings", {}), "items": visible,
            "planned_minutes": sum(i["minutes"] for i in visible), "waiting_revisions": row.get("waiting", 0),
            "note": "Anything that does not fit waits. Nothing is lost by taking a day off."}


async def change_item(db, user, question_id: str, action: str) -> dict:
    user_id = ObjectId(str(user.id))
    today = local_date(utcnow(), user.timezone)
    await queue(db, user)
    status = {"remove": "removed", "postpone": "postponed", "restore": "todo"}[action]
    changed = await db["daily_queues"].update_one(
        {"user_id": user_id, "date": today.isoformat(), "items.question_id": question_id}, {"$set": {"items.$.status": status}})
    if not changed.matched_count:
        raise AppError(404, "That is not in today's plan.")
    if action == "postpone":
        from datetime import timedelta
        await db["review_items"].update_one({"user_id": user_id, "question_id": oid(question_id)},
                                            {"$set": {"due_on": (today + timedelta(days=1)).isoformat()}})
    return await queue(db, user)
