"""
Staged imports: rows are stored, compared with what is live, and only change the catalog
when an admin approves. Every change is journalled so the latest import can be rolled back.
"""
import hashlib
import json
from datetime import date, timedelta

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from ..core.clock import utcnow
from ..core.errors import AppError
from ..services.account import PROGRESS_COLLECTIONS
from ..services.pattern_service import get_pattern_service
from .identity import company_slug

CHUNK = 2000
SAMPLE = 25


def checksum(rows: list, meta: dict) -> str:
    body = json.dumps([sorted(rows, key=lambda r: (r["company"], r["timeframe"], r["slug"])), meta.get("source_name"), meta.get("snapshot_date"), bool(meta.get("partial"))], sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()


def dedupe(rows: list) -> tuple[list, int]:
    best: dict = {}
    for row in rows:
        key = (company_slug(row["company"]), row["timeframe"], row["slug"])
        if key not in best or (row["frequency"] or 0) > (best[key]["frequency"] or 0):
            best[key] = row
    return list(best.values()), len(rows) - len(best)


async def stage(db, rows: list, errors: list, meta: dict, actor: str) -> dict:
    """Store a candidate snapshot. Importing the same content again returns the same one."""
    if not rows:
        raise AppError(422, "No usable rows were found.", extra={"errors": errors[:200]})
    snapshot_date = meta.get("snapshot_date") or None
    if snapshot_date:
        try:
            date.fromisoformat(snapshot_date)
        except ValueError:
            raise AppError(422, "Snapshot date must be YYYY-MM-DD")
    rows, duplicates = dedupe(rows)
    digest = checksum(rows, meta)
    same = await db["dataset_snapshots"].find_one({"checksum": digest, "status": {"$in": ["pending", "active"]}})
    if same:
        return same
    doc = {
        "status": "staging", "checksum": digest, "created_at": utcnow(), "created_by": actor,
        "source_name": (meta.get("source_name") or "Manual upload")[:120],
        "source_url": (meta.get("source_url") or "")[:300],
        "license": (meta.get("license") or "Not stated")[:200],
        "snapshot_date": snapshot_date, "row_count": len(rows), "duplicate_count": duplicates,
        "error_count": len(errors), "errors": errors[:500], "partial": bool(meta.get("partial")),
    }
    doc["_id"] = (await db["dataset_snapshots"].insert_one(doc)).inserted_id
    for start in range(0, len(rows), CHUNK):
        await db["snapshot_rows"].insert_one({"snapshot_id": doc["_id"], "n": start // CHUNK, "rows": rows[start:start + CHUNK]})
    doc["status"] = "pending"
    await db["dataset_snapshots"].update_one({"_id": doc["_id"]}, {"$set": {"status": "pending"}})
    return doc


async def load_rows(db, snapshot_id) -> list:
    rows: list = []
    async for chunk in db["snapshot_rows"].find({"snapshot_id": snapshot_id}, sort=[("n", 1)]):
        rows += chunk["rows"]
    return rows


async def plan(db, rows: list, partial: bool = False) -> dict:
    """Work out what activating these rows would change. Reads only. A partial list removes nothing."""
    companies = {c.get("slug") or company_slug(c["name"]): c async for c in db["companies"].find({})}
    by_name = {company_slug(c["name"]): c for c in companies.values()}
    find_company = lambda name: companies.get(company_slug(name)) or by_name.get(company_slug(name))
    problems = {p["slug"]: p async for p in db["problems"].find({}, {"statement_html": 0, "code_snippets": 0, "statement_text": 0})}

    new_companies, new_problems, updates = {}, {}, {}
    for row in rows:
        if row["company"] and not find_company(row["company"]):
            new_companies.setdefault(company_slug(row["company"]), row["company"])
        existing = problems.get(row["slug"])
        if not existing:
            found = new_problems.setdefault(row["slug"], dict(row))
            if row["topics"] and not found["topics"]:
                found["topics"] = row["topics"]
            continue
        changes = {}
        locked = set(existing.get("admin_edited") or [])  # an admin's corrections win over imports
        for field in ("title", "difficulty", "topics"):
            if row[field] and row[field] != existing.get(field) and field not in locked:
                changes[field] = row[field]
        if existing.get("removed") and "removed" not in locked:
            changes["removed"] = False
        if changes:
            updates[row["slug"]] = changes

    scopes = {(company_slug(r["company"]), r["timeframe"]) for r in rows if r["company"]}
    ids = [c["_id"] for s, _ in scopes if (c := find_company(s))]
    live: dict = {}
    if ids:
        async for a in db["associations"].find({"company_id": {"$in": ids}}):
            live[(a["company_id"], a["timeframe"], a["problem_id"])] = a

    added, modified, unchanged, seen = [], [], 0, set()
    for row in rows:
        if not row["company"]:
            continue  # a problem list with no company adds problems only
        company, problem = find_company(row["company"]), problems.get(row["slug"])
        key = (company["_id"], row["timeframe"], problem["_id"]) if company and problem else None
        current = live.get(key) if key else None
        if not current:
            added.append(row)
            continue
        seen.add(key)
        changes = {f: row[f] for f in ("frequency", "acceptance_rate") if row[f] is not None and row[f] != current.get(f)}
        if not current.get("active"):
            changes["active"] = True
        if changes:
            modified.append((current, changes))
        else:
            unchanged += 1
    scope_ids = {(find_company(s)["_id"], t) for s, t in scopes if find_company(s)}
    removed = [] if partial else [a for key, a in live.items() if a.get("active") and (key[0], key[1]) in scope_ids and key not in seen]

    return {"find_company": find_company, "problems": problems, "new_companies": new_companies, "new_problems": new_problems,
            "problem_updates": updates, "added": added, "modified": modified, "removed": removed, "unchanged": unchanged}


async def preview(db, snapshot: dict) -> dict:
    result = await plan(db, await load_rows(db, snapshot["_id"]), snapshot.get("partial", False))
    title = lambda row: f"{row['company']} · {row['timeframe']} · {row['title']}"
    return {
        "counts": {
            "new_companies": len(result["new_companies"]), "new_problems": len(result["new_problems"]),
            "changed_problems": len(result["problem_updates"]), "added": len(result["added"]),
            "modified": len(result["modified"]), "removed": len(result["removed"]), "unchanged": result["unchanged"],
            "duplicates": snapshot.get("duplicate_count", 0), "errors": snapshot.get("error_count", 0),
        },
        "samples": {
            "added": [title(r) for r in result["added"][:SAMPLE]],
            "removed": [str(a["problem_id"]) for a in result["removed"][:SAMPLE]],
            "new_companies": sorted(result["new_companies"].values())[:SAMPLE],
        },
        "errors": snapshot.get("errors", [])[:100],
    }


class catalog_lock:
    """One catalog change at a time, across workers. Expires in case a process dies holding it."""

    def __init__(self, db):
        self.db, self.token = db, str(ObjectId())

    async def __aenter__(self):
        now = utcnow()
        await self.db["locks"].delete_one({"_id": "catalog", "expires_at": {"$lt": now}})
        try:
            await self.db["locks"].insert_one({"_id": "catalog", "owner": self.token, "expires_at": now + timedelta(minutes=15)})
        except DuplicateKeyError:
            raise AppError(409, "Another catalog change is running. Try again in a few minutes.", code="catalog_busy")

    async def __aexit__(self, *_):
        await self.db["locks"].delete_one({"_id": "catalog", "owner": self.token})


async def _journal(db, snapshot_id, collection: str, doc_id, before: dict | None):
    await db["catalog_undo"].insert_one({"snapshot_id": snapshot_id, "collection": collection, "doc_id": doc_id, "before": before})


async def _update(db, snapshot_id, collection: str, doc: dict, changes: dict):
    full = await db[collection].find_one({"_id": doc["_id"]})
    await _journal(db, snapshot_id, collection, doc["_id"], full)
    await db[collection].update_one({"_id": doc["_id"]}, {"$set": {**changes, "updated_at": utcnow()}})


async def _insert(db, snapshot_id, collection: str, doc: dict):
    doc.setdefault("_id", ObjectId())
    await _journal(db, snapshot_id, collection, doc["_id"], None)
    await db[collection].insert_one(doc)
    return doc


async def activate(db, snapshot_id: ObjectId, actor: str) -> dict:
    async with catalog_lock(db):
        snapshot = await db["dataset_snapshots"].find_one({"_id": snapshot_id})
        if not snapshot:
            raise AppError(404, "Import not found")
        if snapshot["status"] == "active":
            return snapshot
        if snapshot["status"] not in ("pending", "applying"):
            raise AppError(409, f"This import is {snapshot['status']} and cannot be activated.")
        await db["dataset_snapshots"].update_one({"_id": snapshot_id}, {"$set": {"status": "applying"}})
        try:
            await _apply(db, snapshot_id, await plan(db, await load_rows(db, snapshot_id), snapshot.get("partial", False)))
        except Exception:
            await _undo(db, snapshot_id)
            await db["dataset_snapshots"].update_one({"_id": snapshot_id}, {"$set": {"status": "pending"}})
            raise
        await db["dataset_snapshots"].update_one(
            {"_id": snapshot_id}, {"$set": {"status": "active", "activated_at": utcnow(), "activated_by": actor}})
    return await db["dataset_snapshots"].find_one({"_id": snapshot_id})


async def _apply(db, snapshot_id, result: dict):
    now, patterns = utcnow(), get_pattern_service()
    companies = {}
    for slug, name in result["new_companies"].items():
        companies[slug] = await _insert(db, snapshot_id, "companies", {"name": name, "slug": slug, "created_at": now, "updated_at": now})
    find_company = lambda name: companies.get(company_slug(name)) or result["find_company"](name)

    problems = dict(result["problems"])
    for slug, row in result["new_problems"].items():
        problems[slug] = await _insert(db, snapshot_id, "problems", {
            "slug": slug, "title": row["title"], "difficulty": row["difficulty"], "link": row["link"], "topics": row["topics"],
            "patterns": patterns.derive_patterns(row["topics"]), "removed": False, "legacy_question_ids": [], "source": "import",
            "created_at": now, "updated_at": now})
    for slug, changes in result["problem_updates"].items():
        if "topics" in changes:
            changes["patterns"] = patterns.derive_patterns(changes["topics"])
        await _update(db, snapshot_id, "problems", problems[slug], changes)

    for row in result["added"]:
        company, problem = find_company(row["company"]), problems[row["slug"]]
        await _insert(db, snapshot_id, "associations", {
            "company_id": company["_id"], "problem_id": problem["_id"], "timeframe": row["timeframe"],
            "frequency": row["frequency"], "acceptance_rate": row["acceptance_rate"], "active": True,
            "snapshot_id": snapshot_id, "created_at": now, "updated_at": now})
    for current, changes in result["modified"]:
        await _update(db, snapshot_id, "associations", current, {**changes, "snapshot_id": snapshot_id})
    for current in result["removed"]:
        # Marked, never deleted: progress and history stay attached to the problem.
        await _update(db, snapshot_id, "associations", current, {"active": False, "removed_by": snapshot_id})


async def _has_learner_work(db, problem_id) -> bool:
    for name in PROGRESS_COLLECTIONS:
        if await db[name].find_one({"$or": [{"question_id": problem_id}, {"problem_id": problem_id}]}):
            return True
    return False


async def _undo(db, snapshot_id):
    entries = [e async for e in db["catalog_undo"].find({"snapshot_id": snapshot_id}, sort=[("_id", -1)])]
    for entry in entries:
        collection, doc_id, before = entry["collection"], entry["doc_id"], entry["before"]
        if before is not None:
            await db[collection].replace_one({"_id": doc_id}, before, upsert=True)
        elif collection == "problems" and await _has_learner_work(db, doc_id):
            # Someone has worked on it since: keep their history, hide the problem.
            await db[collection].update_one({"_id": doc_id}, {"$set": {"removed": True}})
        else:
            await db[collection].delete_one({"_id": doc_id})
    await db["catalog_undo"].delete_many({"snapshot_id": snapshot_id})


async def rollback(db, snapshot_id: ObjectId, actor: str) -> dict:
    async with catalog_lock(db):
        snapshot = await db["dataset_snapshots"].find_one({"_id": snapshot_id})
        if not snapshot or snapshot["status"] != "active" or snapshot.get("kind") == "migration":
            raise AppError(409, "Only an active import can be rolled back.")
        newer = await db["dataset_snapshots"].find_one({"status": "active", "activated_at": {"$gt": snapshot["activated_at"]}})
        if newer:
            raise AppError(409, "A newer import is active. Roll that one back first.")
        await _undo(db, snapshot_id)
        await db["dataset_snapshots"].update_one(
            {"_id": snapshot_id}, {"$set": {"status": "rolled_back", "rolled_back_at": utcnow(), "rolled_back_by": actor}})
    return await db["dataset_snapshots"].find_one({"_id": snapshot_id})


async def reject(db, snapshot_id: ObjectId):
    result = await db["dataset_snapshots"].update_one({"_id": snapshot_id, "status": "pending"}, {"$set": {"status": "rejected"}})
    if not result.matched_count:
        raise AppError(409, "Only a pending import can be rejected.")
    await db["snapshot_rows"].delete_many({"snapshot_id": snapshot_id})


async def status(db) -> dict:
    """What the catalog currently holds and how old its source says it is."""
    active = await db["dataset_snapshots"].find_one({"status": "active"}, sort=[("activated_at", -1)])
    age = None
    if active and active.get("snapshot_date"):
        age = (utcnow().date() - date.fromisoformat(active["snapshot_date"])).days
    return {
        "active": active and {k: active.get(k) for k in ("source_name", "source_url", "license", "snapshot_date", "activated_at", "row_count")},
        "age_days": age,
        "freshness": "unknown" if age is None else "current" if age <= 45 else "aging" if age <= 180 else "old",
        "problems": await db["problems"].count_documents({}),
        "companies": await db["companies"].count_documents({}),
        "note": "Company frequency comes from community reports as of the snapshot date. It is not live interview data.",
    }
