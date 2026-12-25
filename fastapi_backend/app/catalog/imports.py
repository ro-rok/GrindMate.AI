"""
Staged imports: rows are stored, compared with what is live, and only change the catalog
when an admin approves. Every change is journalled so the latest import can be rolled back.
"""
import hashlib
import json
from datetime import date, timedelta

from bson import ObjectId
from pymongo import DeleteOne, ReplaceOne, UpdateOne
from pymongo.errors import DuplicateKeyError

from ..core.clock import utcnow
from ..core.errors import AppError
from ..services.account import PROGRESS_COLLECTIONS
from ..services.pattern_service import get_pattern_service
from .identity import TIMEFRAMES, company_slug

CHUNK = 2000
BATCH = 1000
SAMPLE = 25
KEEP_UNDO = 3   # how many applied imports can still be rolled back, one after another
KEEP_ROWS = 6   # how many keep their rows for comparison
# Beyond these, an import needs an explicit second yes.
REMOVAL_LIMIT, REMOVAL_FLOOR = 0.2, 10
REJECT_LIMIT, REJECT_FLOOR = 0.01, 5


def batches(items: list, size: int = BATCH):
    for start in range(0, len(items), size):
        yield items[start:start + size]


def checksum(rows: list, meta: dict, scopes: list) -> str:
    body = json.dumps([sorted(rows, key=lambda r: (r["company"], r["timeframe"], r["slug"])), meta.get("source_name"), meta.get("snapshot_date"),
                       bool(meta.get("partial")), bool(meta.get("complete")), scopes], sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()


def dedupe(rows: list) -> tuple[list, int]:
    best: dict = {}
    for row in rows:
        key = (company_slug(row["company"]), row["timeframe"], row["slug"])
        if key not in best or (row["frequency"] or 0) > (best[key]["frequency"] or 0):
            best[key] = row
    return list(best.values()), len(rows) - len(best)


async def stage(db, rows: list, errors: list, meta: dict, actor: str, scopes: set | None = None) -> dict:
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
    scopes = sorted([company, timeframe] for company, timeframe in scopes or ())
    digest = checksum(rows, meta, scopes)
    same = await db["dataset_snapshots"].find_one({"checksum": digest, "status": {"$in": ["pending", "active"]}})
    if same:
        return same
    doc = {
        "status": "staging", "checksum": digest, "created_at": utcnow(), "created_by": actor,
        "source_name": (meta.get("source_name") or "Manual upload")[:120],
        "source_url": (meta.get("source_url") or "")[:300],
        "license": (meta.get("license") or "Not stated")[:200],
        "source_id": meta.get("source_id"), "commit": meta.get("commit"), "permission": (meta.get("permission") or "")[:500],
        "snapshot_date": snapshot_date, "retrieved_at": utcnow(), "row_count": len(rows), "duplicate_count": duplicates,
        "error_count": len(errors), "errors": errors[:500], "partial": bool(meta.get("partial")),
        # complete: these rows are the whole catalog, so anything from a source that is not in them is gone.
        "complete": bool(meta.get("complete")), "scopes": scopes,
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


async def current(db) -> dict | None:
    """The latest full list that is live. Pasted or partial lists do not replace it."""
    return await db["dataset_snapshots"].find_one(
        {"status": "active", "kind": {"$ne": "migration"}, "partial": {"$ne": True}}, sort=[("activated_at", -1)])


def _identify(rows: list, problems: dict) -> tuple[list, dict, int]:
    """
    Give every row the slug of the problem it means. A problem is matched by its slug, by a slug it
    had before, or by its LeetCode number, so a renamed problem stays one problem with its history.
    Returns (rows, {old slug: new alias}, number of rows whose slug and number disagree).
    """
    known = {**{a: p for p in problems.values() for a in p.get("slug_aliases") or []}, **problems}
    numbers = {p["leetcode_id"]: p["slug"] for p in problems.values() if p.get("leetcode_id")}
    aliases, conflicts, out = {}, 0, []
    for row in rows:
        number, found = row.get("leetcode_id"), known.get(row["slug"])
        if found:
            conflicts += bool(number and found.get("leetcode_id") and found["leetcode_id"] != number)
            slug = found["slug"]
        else:
            slug = numbers.get(number, row["slug"]) if number else row["slug"]
            if slug != row["slug"] and slug in problems:
                aliases.setdefault(slug, set()).add(row["slug"])
            if number:
                numbers.setdefault(number, slug)
        out.append(row if slug == row["slug"] else {**row, "slug": slug})
    return dedupe(out)[0], aliases, conflicts


async def plan(db, rows: list, partial: bool = False, scopes: list | None = None, complete: bool = False) -> dict:
    """Work out what activating these rows would change. Reads only. A partial list removes nothing."""
    companies = {c.get("slug") or company_slug(c["name"]): c async for c in db["companies"].find({})}
    by_name = {company_slug(c["name"]): c for c in companies.values()}
    find_company = lambda name: companies.get(company_slug(name)) or by_name.get(company_slug(name))
    problems = {p["slug"]: p async for p in db["problems"].find({}, {"statement_html": 0, "code_snippets": 0, "statement_text": 0})}
    rows, aliases, conflicts = _identify(rows, problems)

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
        if row.get("leetcode_id") and not existing.get("leetcode_id"):
            changes["leetcode_id"] = row["leetcode_id"]
        if existing.get("removed") and "removed" not in locked:
            changes["removed"] = False
        if changes:
            updates.setdefault(row["slug"], {}).update(changes)
    for slug, names in aliases.items():
        updates.setdefault(slug, {})["slug_aliases"] = sorted(names | set(problems[slug].get("slug_aliases") or []))

    covered = {(company_slug(r["company"]), r["timeframe"]): r["company"] for r in rows if r["company"]}
    covered.update({(company_slug(name), timeframe): name for name, timeframe in scopes or []})
    scope_ids = {(c["_id"], timeframe) for (_, timeframe), name in covered.items() if (c := find_company(name))}
    ids = list({company_id for company_id, _ in scope_ids})
    live: dict = {}
    if ids or complete:
        async for a in db["associations"].find({} if complete else {"company_id": {"$in": ids}}):
            live[(a["company_id"], a["timeframe"], a["problem_id"])] = a

    # A pair is new when the company has never listed the problem, in any period.
    pairs = {(company_id, problem_id) for company_id, _, problem_id in live}
    added, modified, unchanged, seen, new_pairs = [], [], 0, set(), set()
    for row in rows:
        if not row["company"]:
            continue  # a problem list with no company adds problems only
        company, problem = find_company(row["company"]), problems.get(row["slug"])
        key = (company["_id"], row["timeframe"], problem["_id"]) if company and problem else None
        found = live.get(key) if key else None
        if not found:
            added.append(row)
            if not company or not problem or (company["_id"], problem["_id"]) not in pairs:
                new_pairs.add((company_slug(row["company"]), row["slug"]))
            continue
        seen.add(key)
        locked = set(found.get("admin_edited") or [])
        changes = {f: row[f] for f in ("frequency", "acceptance_rate") if row[f] is not None and row[f] != found.get(f) and f not in locked}
        if not found.get("active"):
            changes["active"] = True
        if changes:
            modified.append((found, changes))
        else:
            unchanged += 1

    removed, considered = [], 0
    if not partial:
        # A whole catalog also retires lists it no longer has at all, but never what an admin brought by hand.
        by_hand = {s["_id"] async for s in db["dataset_snapshots"].find(
            {"source_id": {"$in": [None, ""]}, "kind": {"$ne": "migration"}}, {"_id": 1})} if complete else set()
        for key, a in live.items():
            if not a.get("active"):
                continue
            if (key[0], key[1]) in scope_ids or (complete and a.get("snapshot_id") not in by_hand):
                considered += 1
                if key not in seen:
                    removed.append(a)

    return {"find_company": find_company, "problems": problems, "new_companies": new_companies, "new_problems": new_problems,
            "problem_updates": updates, "added": added, "modified": modified, "removed": removed, "unchanged": unchanged,
            "new_pairs": new_pairs, "considered": considered, "renamed": sum(len(v) for v in aliases.values()), "conflicts": conflicts}


async def plan_for(db, snapshot: dict) -> dict:
    return await plan(db, await load_rows(db, snapshot["_id"]), snapshot.get("partial", False),
                      snapshot.get("scopes"), snapshot.get("complete", False))


async def warnings_for(db, snapshot: dict, result: dict) -> list[str]:
    """Reasons to look twice. Activating with any of these needs an explicit second yes."""
    found = []
    removed, considered = len(result["removed"]), result["considered"]
    if removed >= REMOVAL_FLOOR and removed > REMOVAL_LIMIT * considered:
        found.append(f"This would retire {removed:,} of the {considered:,} current entries it covers.")
    live = await current(db)
    ours, theirs = snapshot.get("snapshot_date"), (live or {}).get("snapshot_date")
    if ours and theirs and ours < theirs and not snapshot.get("partial"):
        found.append(f"This data is older ({ours}) than what is live ({theirs}).")
    rejected, total = snapshot.get("error_count", 0), snapshot.get("error_count", 0) + snapshot.get("row_count", 0)
    if rejected >= REJECT_FLOOR and rejected > REJECT_LIMIT * total:
        found.append(f"{rejected:,} rows could not be read, so their entries would count as missing.")
    return found


async def preview(db, snapshot: dict) -> dict:
    result = await plan_for(db, snapshot)
    title = lambda row: f"{row['company']} · {row['timeframe']} · {row['title']}"
    return {
        "counts": {
            "new_companies": len(result["new_companies"]), "new_problems": len(result["new_problems"]),
            "changed_problems": len(result["problem_updates"]), "added": len(result["added"]),
            "modified": len(result["modified"]), "removed": len(result["removed"]), "unchanged": result["unchanged"],
            "renamed": result["renamed"], "conflicts": result["conflicts"],
            "duplicates": snapshot.get("duplicate_count", 0), "errors": snapshot.get("error_count", 0),
        },
        "warnings": await warnings_for(db, snapshot, result),
        "samples": {
            "added": [title(r) for r in result["added"][:SAMPLE]],
            "removed": [str(a["problem_id"]) for a in result["removed"][:SAMPLE]],
            "new_companies": sorted(result["new_companies"].values())[:SAMPLE],
        },
        "errors": snapshot.get("errors", [])[:100],
    }


async def compare(db, older: dict, newer: dict) -> dict:
    """What differs between two stored imports, whether or not either is live."""
    sides = []
    for snapshot in (older, newer):
        rows = await load_rows(db, snapshot["_id"])
        if not rows:
            raise AppError(409, "The rows of one of these imports are no longer kept.")
        sides.append({(company_slug(r["company"]), r["timeframe"], r["slug"]): r for r in rows})
    a, b = sides
    companies, problems, pairs = ({k[0] for k in a if k[0]}, {k[0] for k in b if k[0]}), ({k[2] for k in a}, {k[2] for k in b}), (
        {(k[0], k[2]) for k in a}, {(k[0], k[2]) for k in b})
    out = {}
    for name, (before, after) in (("companies", companies), ("problems", problems), ("pairs", pairs), ("entries", (set(a), set(b)))):
        out[name] = {"before": len(before), "after": len(after), "added": len(after - before), "removed": len(before - after)}
    out["frequency_changed"] = sum(a[k]["frequency"] != b[k]["frequency"] for k in a.keys() & b.keys())
    return out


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


# Every change is written to the journal first, then made, a batch at a time.

async def _journal(db, snapshot_id, collection: str, entries: list):
    await db["catalog_undo"].insert_many(
        [{"snapshot_id": snapshot_id, "collection": collection, "doc_id": doc_id, "before": before} for doc_id, before in entries])


async def _insert_all(db, snapshot_id, collection: str, docs: list):
    for chunk in batches(docs):
        for doc in chunk:
            doc.setdefault("_id", ObjectId())
        await _journal(db, snapshot_id, collection, [(doc["_id"], None) for doc in chunk])
        await db[collection].insert_many(chunk)


async def _update_all(db, snapshot_id, collection: str, changes: list):
    """changes: [(id, fields to set)]"""
    for chunk in batches(changes):
        before = {d["_id"]: d async for d in db[collection].find({"_id": {"$in": [i for i, _ in chunk]}})}
        await _journal(db, snapshot_id, collection, [(i, before[i]) for i, _ in chunk])
        now = utcnow()
        await db[collection].bulk_write([UpdateOne({"_id": i}, {"$set": {**fields, "updated_at": now}}) for i, fields in chunk], ordered=False)


async def activate(db, snapshot_id: ObjectId, actor: str, confirm: bool = False) -> dict:
    async with catalog_lock(db):
        snapshot = await db["dataset_snapshots"].find_one({"_id": snapshot_id})
        if not snapshot:
            raise AppError(404, "Import not found")
        if snapshot["status"] == "active":
            return snapshot
        if snapshot["status"] not in ("pending", "applying"):
            raise AppError(409, f"This import is {snapshot['status']} and cannot be activated.")
        result = await plan_for(db, snapshot)
        # One left half-applied was already confirmed; finishing it is safer than stopping.
        if snapshot["status"] == "pending" and not confirm and (found := await warnings_for(db, snapshot, result)):
            raise AppError(409, " ".join(found), code="needs_confirmation", extra={"warnings": found})
        await db["dataset_snapshots"].update_one({"_id": snapshot_id}, {"$set": {"status": "applying"}})
        try:
            await _apply(db, snapshot_id, result)
        except Exception:
            await _undo(db, snapshot_id)
            await db["dataset_snapshots"].update_one({"_id": snapshot_id}, {"$set": {"status": "pending"}})
            raise
        await db["dataset_snapshots"].update_one(
            {"_id": snapshot_id}, {"$set": {"status": "active", "activated_at": utcnow(), "activated_by": actor}})
        await _prune(db)
    return await db["dataset_snapshots"].find_one({"_id": snapshot_id})


async def _apply(db, snapshot_id, result: dict):
    now, patterns = utcnow(), get_pattern_service()
    had_lists = await db["associations"].find_one({}, {"_id": 1}) is not None
    companies = {slug: {"_id": ObjectId(), "name": name, "slug": slug, "created_at": now, "updated_at": now}
                 for slug, name in result["new_companies"].items()}
    await _insert_all(db, snapshot_id, "companies", list(companies.values()))
    find_company = lambda name: companies.get(company_slug(name)) or result["find_company"](name)

    problems = dict(result["problems"])
    fresh = []
    for slug, row in result["new_problems"].items():
        problems[slug] = {
            "_id": ObjectId(), "slug": slug, "title": row["title"], "difficulty": row["difficulty"], "link": row["link"],
            "topics": row["topics"], "patterns": patterns.derive_patterns(row["topics"]), "removed": False,
            "legacy_question_ids": [], "source": "import", "created_at": now, "updated_at": now,
            **({"leetcode_id": row["leetcode_id"]} if row.get("leetcode_id") else {})}
        fresh.append(problems[slug])
    await _insert_all(db, snapshot_id, "problems", fresh)

    changed = []
    for slug, changes in result["problem_updates"].items():
        if "topics" in changes:
            changes = {**changes, "patterns": patterns.derive_patterns(changes["topics"])}
        changed.append((problems[slug]["_id"], changes))
    await _update_all(db, snapshot_id, "problems", changed)

    links = []
    for row in result["added"]:
        company, problem = find_company(row["company"]), problems[row["slug"]]
        link = {"company_id": company["_id"], "problem_id": problem["_id"], "timeframe": row["timeframe"],
                "frequency": row["frequency"], "acceptance_rate": row["acceptance_rate"], "active": True,
                "snapshot_id": snapshot_id, "created_at": now, "updated_at": now}
        # On a first load everything would be "new", which tells nobody anything.
        if had_lists and (company_slug(row["company"]), row["slug"]) in result["new_pairs"]:
            link["new_in"] = snapshot_id
        links.append(link)
    await _insert_all(db, snapshot_id, "associations", links)
    await _update_all(db, snapshot_id, "associations",
                      [(a["_id"], {**changes, "snapshot_id": snapshot_id}) for a, changes in result["modified"]])
    # Marked, never deleted: progress and history stay attached to the problem.
    await _update_all(db, snapshot_id, "associations",
                      [(a["_id"], {"active": False, "removed_by": snapshot_id}) for a in result["removed"]])


async def _worked_on(db, problem_ids: list) -> set:
    found: set = set()
    for chunk in batches(problem_ids):
        for name in PROGRESS_COLLECTIONS:
            for field in ("question_id", "problem_id"):
                found.update(await db[name].distinct(field, {field: {"$in": chunk}}))
    return found


async def _undo(db, snapshot_id):
    entries = [e async for e in db["catalog_undo"].find({"snapshot_id": snapshot_id}, sort=[("_id", -1)])]
    worked = await _worked_on(db, [e["doc_id"] for e in entries if e["collection"] == "problems" and e["before"] is None])
    operations: dict = {}
    for entry in entries:
        collection, doc_id, before = entry["collection"], entry["doc_id"], entry["before"]
        if before is not None:
            operation = ReplaceOne({"_id": doc_id}, before, upsert=True)
        elif collection == "problems" and doc_id in worked:
            # Someone has worked on it since: keep their history, hide the problem.
            operation = UpdateOne({"_id": doc_id}, {"$set": {"removed": True}})
        else:
            operation = DeleteOne({"_id": doc_id})
        operations.setdefault(collection, []).append(operation)
    for collection, ops in operations.items():
        for chunk in batches(ops):
            await db[collection].bulk_write(chunk)
    await db["catalog_undo"].delete_many({"snapshot_id": snapshot_id})


async def _prune(db):
    """Old journals and rows are dropped so a free database does not fill up. The history entry stays."""
    applied = [s async for s in db["dataset_snapshots"].find(
        {"status": "active", "kind": {"$ne": "migration"}}, {"_id": 1}, sort=[("activated_at", -1)])]
    for old in applied[KEEP_UNDO:]:
        await db["catalog_undo"].delete_many({"snapshot_id": old["_id"]})
        await db["dataset_snapshots"].update_one({"_id": old["_id"]}, {"$set": {"pruned": True}})
    for old in applied[KEEP_ROWS:]:
        await db["snapshot_rows"].delete_many({"snapshot_id": old["_id"]})


async def rollback(db, snapshot_id: ObjectId, actor: str) -> dict:
    async with catalog_lock(db):
        snapshot = await db["dataset_snapshots"].find_one({"_id": snapshot_id})
        if not snapshot or snapshot["status"] != "active" or snapshot.get("kind") == "migration":
            raise AppError(409, "Only an active import can be rolled back.")
        if snapshot.get("pruned"):
            raise AppError(409, "This import is too old to roll back.")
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
    live = await current(db)
    age = None
    if live and live.get("snapshot_date"):
        age = (utcnow().date() - date.fromisoformat(live["snapshot_date"])).days
    return {
        "active": live and {k: live.get(k) for k in (
            "source_name", "source_url", "license", "snapshot_date", "retrieved_at", "activated_at", "row_count")},
        "age_days": age,
        "freshness": "unknown" if age is None else "current" if age <= 45 else "aging" if age <= 180 else "old",
        "problems": await db["problems"].count_documents({}),
        "companies": await db["companies"].count_documents({}),
        "timeframes": {k: n for k in TIMEFRAMES if (n := await db["associations"].count_documents({"timeframe": k, "active": True}))},
        "note": "Company frequency comes from community reports as of the snapshot date. It is not live interview data.",
    }
