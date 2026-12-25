"""
Move from one question document per (company, timeframe) to one canonical problem.

    python -m app.catalog.migrate              # report what would change, writes nothing
    python -m app.catalog.migrate --apply
    python -m app.catalog.migrate --rollback

The `questions` collection is left untouched. A problem keeps the id of one of its old rows, so
existing links and saved ids keep working. Every learner record that is merged or re-pointed is
copied to `migration_archive` first; rollback puts those copies back exactly.
"""
import argparse
import asyncio
import json
from collections import Counter, defaultdict

from ..core.clock import aware, utcnow
from ..models.question import topics_to_text
from ..services.pattern_service import get_pattern_service
from .identity import as_percent, problem_slug
from .imports import batches, catalog_lock

RUN = "canonical-v1"
# Collections that point at a question, and the fields that make a row unique per learner.
PROGRESS = {
    "user_questions": ("user_id",),
    "hint_unlocks": ("user_id", "hint_level"),
    "session_states": ("user_id",),
    "chat_messages": None,  # many rows per question: re-pointed only
    "tutor_sessions": None,
    "tutor_session_metadata": None,
}
CONTENT_FIELDS = ("leetcode_content", "leetcode_code_snippets", "leetcode_question_id", "leetcode_example_testcases", "statement", "constraints", "examples")


def removed(row: dict) -> bool:
    return bool(row.get("removed")) or bool((row.get("metadata") or {}).get("removed_on"))


async def group_rows(db):
    groups, unidentified = defaultdict(list), []
    async for row in db["questions"].find({}):
        slug = problem_slug(row)
        (groups[slug].append(row) if slug else unidentified.append(str(row["_id"])))
    return groups, unidentified


async def build_report(db) -> tuple[dict, dict]:
    groups, unidentified = await group_rows(db)
    weight = Counter()
    for name in PROGRESS:
        async for doc in db[name].find({}, {"question_id": 1}):
            weight[doc.get("question_id")] += 1
    edited = {d.get("metadata", {}).get("question_id") async for d in db["admin_audit_logs"].find({"action": "question_edit"})}

    existing = {p["slug"]: p async for p in db["problems"].find({}, {"slug": 1, "legacy_question_ids": 1})}
    plans, conflicts = {}, []
    for slug, rows in groups.items():
        # Admin-corrected rows speak for the problem, then the one with most learner data, then the oldest.
        rows.sort(key=lambda r: (str(r["_id"]) not in edited, -weight[r["_id"]], r["_id"]))
        for field in ("title", "difficulty"):
            values = {str(r.get(field, "")).strip() for r in rows}
            if len(values) > 1:
                conflicts.append({"slug": slug, "field": field, "values": sorted(values), "kept": str(rows[0].get(field, ""))})
        plans[slug] = {"rows": rows, "canonical_id": existing[slug]["_id"] if slug in existing else rows[0]["_id"],
                       "admin_edited": str(rows[0]["_id"]) in edited}
    report = {
        "question_rows": sum(len(r) for r in groups.values()), "canonical_problems": len(groups),
        "duplicate_rows_merged": sum(len(r) - 1 for r in groups.values()),
        "rows_without_identity": unidentified, "conflicts": conflicts,
    }
    return report, plans


async def _archive(db, collection: str, doc: dict):
    if not await db["migration_archive"].find_one({"run": RUN, "collection": collection, "doc._id": doc["_id"]}):
        await db["migration_archive"].insert_one({"run": RUN, "collection": collection, "doc": doc})


def _merge(collection: str, docs: list[dict]) -> dict:
    """Combine one learner's rows for the same problem without losing anything they achieved."""
    merged = dict(docs[0])
    dates = lambda field, pick: (lambda v: pick(v) if v else None)([aware(d[field]) for d in docs if d.get(field)])
    if collection == "user_questions":
        solved = [d for d in docs if d.get("solved")]
        merged["solved"] = bool(solved)
        merged["solved_at"] = min((aware(d["solved_at"]) for d in solved if d.get("solved_at")), default=None)
        merged["time_spent_seconds"] = sum(int(d.get("time_spent_seconds") or 0) for d in docs)
        merged["attempts"] = sum(int(d.get("attempts") or 0) for d in docs)
        merged["last_attempt_at"] = dates("last_attempt_at", max)
        merged["created_at"] = dates("created_at", min)
        merged["updated_at"] = dates("updated_at", max)
        merged["timer_is_running"], merged["timer_started_at"] = False, None
    elif collection == "hint_unlocks":
        merged["unlocked_at"] = dates("unlocked_at", min)
    else:
        merged = dict(max(docs, key=lambda d: aware(d.get("updated_at") or d.get("created_at")) or aware(utcnow().replace(year=1970))))
    return merged


async def apply(db) -> dict:
    async with catalog_lock(db):
        report, plans = await build_report(db)
        now, patterns = utcnow(), get_pattern_service()
        alias, problem_ids = {}, {}
        # Read once and write in batches: a request per row takes most of an hour against a hosted database.
        have = {p["slug"] async for p in db["problems"].find({}, {"slug": 1})}
        current = {(a["company_id"], a["problem_id"], a["timeframe"]): a async for a in db["associations"].find({})}
        new_problems, new_links, raised = [], {}, {}
        for slug, plan in plans.items():
            rows, pid = plan["rows"], plan["canonical_id"]
            lead = rows[0]
            topics = []
            for r in rows:
                topics += [t.strip() for t in (topics_to_text(r.get("topics")) or "").split(",") if t.strip()]
            topics = ", ".join(dict.fromkeys(topics))
            legacy = [r["_id"] for r in rows]
            if slug in have:
                await db["problems"].update_one({"_id": pid}, {"$addToSet": {"legacy_question_ids": {"$each": legacy}}})
            else:
                doc = {"_id": pid, "slug": slug, "title": lead.get("title", slug), "difficulty": str(lead.get("difficulty", "MEDIUM")).upper(),
                       "link": lead.get("link") or f"https://leetcode.com/problems/{slug}/", "topics": topics,
                       "patterns": patterns.derive_patterns(topics), "removed": all(removed(r) for r in rows),
                       "legacy_question_ids": legacy, "source": lead.get("source", "github_csv"),
                       "admin_edited": ["title", "difficulty", "topics"] if plan["admin_edited"] else [],
                       "created_at": lead.get("created_at") or now, "updated_at": now, "migration": RUN}
                for field in CONTENT_FIELDS:
                    value = next((r[field] for r in rows if r.get(field)), None)
                    if value:
                        doc[field] = value
                new_problems.append(doc)
            for row in rows:
                alias[row["_id"]], problem_ids[slug] = pid, pid
                if not row.get("company_id"):
                    continue
                key = {"company_id": row["company_id"], "problem_id": pid, "timeframe": row.get("timeframe") or "all_time"}
                frequency = float(row.get("frequency") or 0)
                at = (key["company_id"], pid, key["timeframe"])
                link = current.get(at) or new_links.get(at)
                if link:
                    # Current if any of its old rows is, whichever one came first.
                    if at not in current and not removed(row):
                        link["active"] = True
                    if frequency > (link.get("frequency") or 0) and link.get("migration") == RUN:
                        link["frequency"] = frequency
                        if at in current:
                            raised[link["_id"]] = frequency
                    continue
                new_links[at] = {**key, "frequency": frequency, "acceptance_rate": as_percent(row.get("acceptance_rate")),
                                 "active": not removed(row), "legacy_question_id": row["_id"],
                                 "created_at": row.get("created_at") or now, "updated_at": row.get("updated_at") or now,
                                 "migration": RUN}

        for name, docs in (("problems", new_problems), ("associations", list(new_links.values()))):
            for chunk in batches(docs):
                await db[name].insert_many(chunk)
        for link_id, frequency in raised.items():
            await db["associations"].update_one({"_id": link_id}, {"$set": {"frequency": frequency}})

        report["progress"] = await repoint(db, alias)
        if not await db["dataset_snapshots"].find_one({"checksum": RUN}):
            await db["dataset_snapshots"].insert_one({
                "kind": "migration", "status": "active", "checksum": RUN, "created_at": now, "activated_at": now, "created_by": "migration",
                "source_name": "Existing GrindMate data (community CSV imports and admin edits)", "source_url": "",
                "license": "Not stated by the source", "snapshot_date": None, "row_count": report["question_rows"],
                "duplicate_count": report["duplicate_rows_merged"], "error_count": len(report["conflicts"]), "errors": report["conflicts"][:500]})
        return report


async def repoint(db, alias: dict) -> dict:
    """Point learner records at canonical ids, merging where one learner has rows for the same problem."""
    counts = {}
    for collection, unique in PROGRESS.items():
        groups = defaultdict(list)
        async for doc in db[collection].find({"question_id": {"$in": list(alias)}}):
            key = (alias[doc["question_id"]],) + tuple(doc.get(f) for f in unique) if unique else (doc["_id"],)
            groups[key].append(doc)
        moved = merged_away = 0
        for docs in groups.values():
            target = alias[docs[0]["question_id"]]
            if len(docs) == 1 and docs[0]["question_id"] == target:
                continue
            docs.sort(key=lambda d: (d["question_id"] != target, d["_id"]))
            for doc in docs:
                await _archive(db, collection, doc)
            keep = _merge(collection, docs) if len(docs) > 1 else dict(docs[0])
            keep["_id"] = docs[0]["_id"]
            keep.setdefault("legacy_question_id", keep["question_id"])
            keep["question_id"] = target
            for extra in docs[1:]:
                await db[collection].delete_one({"_id": extra["_id"]})
                merged_away += 1
            await db[collection].replace_one({"_id": keep["_id"]}, keep)
            moved += 1
        counts[collection] = {"repointed": moved, "merged_into_another": merged_away}
    return counts


async def rollback(db) -> dict:
    async with catalog_lock(db):
        if await db["dataset_snapshots"].find_one({"status": "active", "kind": {"$ne": "migration"}}):
            raise SystemExit("A later import is active. Roll it back before undoing the migration.")
        restored = 0
        async for entry in db["migration_archive"].find({"run": RUN}):
            await db[entry["collection"]].replace_one({"_id": entry["doc"]["_id"]}, entry["doc"], upsert=True)
            restored += 1
        await db["associations"].delete_many({"migration": RUN})
        await db["problems"].delete_many({"migration": RUN})
        await db["dataset_snapshots"].delete_many({"checksum": RUN})
        await db["migration_archive"].delete_many({"run": RUN})
        return {"restored_records": restored}


async def needs_migration(db) -> bool:
    return await db["problems"].count_documents({}, limit=1) == 0 and await db["questions"].count_documents({}, limit=1) > 0


async def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--apply", action="store_true")
    group.add_argument("--rollback", action="store_true")
    args = parser.parse_args()

    from ..db import get_database
    from ..init_db import create_indexes

    db = get_database()
    if args.rollback:
        result = await rollback(db)
    elif args.apply:
        await create_indexes(db)
        result = await apply(db)
    else:
        result, _ = await build_report(db)
        result["dry_run"] = True
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())
