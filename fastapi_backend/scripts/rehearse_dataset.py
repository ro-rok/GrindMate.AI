"""
Rehearse the whole dataset move on invented data, and check nothing a learner made is lost.

    python -m scripts.rehearse_dataset [--uri mongodb://127.0.0.1:27027] [--rows 36000] [--out result.json]

It builds data shaped like the old one-document-per-company-and-period layout, migrates it, imports a
newer dataset, rolls that back, then rolls the migration back, comparing records at every step. It
only runs against a MongoDB on this machine, in a database it creates and drops itself.
"""
import argparse
import asyncio
import base64
import json
import os
import random
import secrets
import sys
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

DB = "grindmate_rehearsal"
# What a learner or an administrator made. An import must not change any of it.
LEARNER = ("users", "user_questions", "hint_unlocks", "session_states", "chat_messages", "tutor_sessions",
           "workspaces", "code_snapshots", "attempts", "admin_audit_logs")
CATALOG = ("problems", "associations", "companies")
TIMEFRAMES = ("30_days", "60_days", "90_days", "all_time", "all_time", "more_than_six_months")


def configure(uri: str) -> None:
    if urlparse(uri).hostname not in ("127.0.0.1", "localhost", "::1"):
        sys.exit("Refusing: the rehearsal drops its database, so it only runs against MongoDB on this machine.")
    os.environ.update(APP_ENV="test", MONGODB_URI=f"{uri.rstrip('/')}/{DB}", MONGODB_DB_NAME=DB,
                      SECRET_KEY=secrets.token_hex(32), DATASET_SOURCES="",
                      ENCRYPTION_KEY=base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())


async def dump(db, names) -> dict:
    return {n: sorted([repr(sorted(d.items())) async for d in db[n].find({})]) for n in names}


async def learner_view(db, slug_of: dict) -> dict:
    """What each learner sees, keyed by problem name rather than by record id."""
    solved, hints, chats = set(), set(), {}
    async for d in db["user_questions"].find({"solved": True}):
        solved.add((str(d["user_id"]), slug_of[d["question_id"]]))
    async for d in db["hint_unlocks"].find({}):
        hints.add((str(d["user_id"]), slug_of[d["question_id"]], d["hint_level"]))
    async for d in db["chat_messages"].find({}):
        key = (str(d["user_id"]), slug_of[d["question_id"]], d["content"])
        chats[key] = chats.get(key, 0) + 1
    return {"solved": solved, "hints": hints, "chats": chats}


async def seed(db, total: int, rnd: random.Random) -> dict:
    from bson import ObjectId

    early = datetime(2026, 3, 1, tzinfo=timezone.utc)
    companies = [{"_id": ObjectId(), "name": f"Company {n}", "slug": f"company-{n}"} for n in range(424)]
    await db["companies"].insert_many(companies)
    keys = {(p % 424, "all_time", p) for p in range(3000)}
    while len(keys) < total:
        keys.add((min(int(rnd.expovariate(1 / 60)), 423), rnd.choice(TIMEFRAMES), rnd.randrange(3000)))
    rows = [{"_id": ObjectId(), "title": f"Problem {p}", "titleSlug": f"problem-{p}", "difficulty": "EASY", "topics": "Array",
             "timeframe": t, "link": f"https://leetcode.com/problems/problem-{p}/", "company_id": companies[c]["_id"],
             "frequency": rnd.randrange(100), "acceptance_rate": 0.5, "created_at": early, "source": "github_csv"}
            for c, t, p in sorted(keys)]
    await db["questions"].insert_many(rows)

    users = [{"_id": ObjectId(), "email": f"learner{n}@example.com", "username": f"learner{n}"} for n in range(50)]
    await db["users"].insert_many(users)
    for user in users:
        picked = rnd.sample(rows, 40)
        await db["user_questions"].insert_many([{"user_id": user["_id"], "question_id": r["_id"], "solved": rnd.random() < .5,
                                                 "solved_at": early, "time_spent_seconds": rnd.randrange(600)} for r in picked])
        await db["hint_unlocks"].insert_many([{"user_id": user["_id"], "question_id": r["_id"], "hint_level": 1, "unlocked_at": early}
                                              for r in picked[:8]])
        await db["chat_messages"].insert_many([{"user_id": user["_id"], "question_id": r["_id"], "role": "user",
                                                "content": f"message {n}", "created_at": early} for n, r in enumerate(picked[:5])])
    edited = rows[0]
    await db["questions"].update_one({"_id": edited["_id"]}, {"$set": {"difficulty": "HARD"}})
    await db["admin_audit_logs"].insert_one({"action": "question_edit", "metadata": {"question_id": str(edited["_id"])}, "created_at": early})  # a string, as the old app wrote it
    return {"rows": rows, "users": users, "edited_slug": edited["titleSlug"]}


def newer(rows: list, names: dict, rnd: random.Random) -> list:
    """A later snapshot: most entries stay, some go, frequencies move, and new problems appear."""
    keys = sorted({(names[r["company_id"]], r["timeframe"], r["titleSlug"]) for r in rows})
    kept = rnd.sample(keys, int(len(keys) * .9))
    fresh = [(f"Company {rnd.randrange(424)}", "30_days", f"problem-{3000 + n}") for n in range(150)]
    return [{"company": c, "timeframe": t, "slug": s, "title": s.replace("-", " ").title(), "difficulty": "EASY",
             "link": f"https://leetcode.com/problems/{s}/", "frequency": rnd.randrange(100), "acceptance_rate": 50.0,
             "topics": "Array", "leetcode_id": None} for c, t, s in kept + fresh]


async def rehearse(total: int) -> dict:
    from app.catalog import imports, migrate
    from app.db import get_database
    from app.init_db import create_indexes

    db, rnd, checks, timings, out = get_database(), random.Random(20261220), {}, {}, {}
    await db.client.drop_database(DB)

    async def timed(name, call):
        start = time.perf_counter()
        value = await call
        timings[name] = round(time.perf_counter() - start, 2)
        return value

    seeded = await seed(db, total, rnd)
    legacy_slug = {r["_id"]: r["titleSlug"] for r in seeded["rows"]}
    original = await dump(db, ("questions", "companies") + LEARNER)
    before_view = await learner_view(db, legacy_slug)
    await create_indexes(db)

    report, _ = await timed("migration report", migrate.build_report(db))
    checks["dry run writes nothing"] = await dump(db, ("questions", "companies") + LEARNER) == original
    await timed("migration apply", migrate.apply(db))
    slug_of = {p["_id"]: p["slug"] async for p in db["problems"].find({})}
    out["migration"] = {k: report[k] for k in ("question_rows", "canonical_problems", "duplicate_rows_merged") if k in report}
    checks["one problem per slug"] = len(slug_of) == len(set(legacy_slug.values()))
    checks["solved, hints and chats survive the migration"] = await learner_view(db, slug_of) == before_view
    checks["old question documents untouched"] = await dump(db, ("questions",)) == {"questions": original["questions"]}
    edited = await db["problems"].find_one({"slug": seeded["edited_slug"]})
    checks["administrator's difficulty carried over"] = edited["difficulty"] == "HARD" and "difficulty" in edited["admin_edited"]

    # Records that only exist after the upgrade: notes and drafts, snapshots, attempts, a tutor session.
    for user in seeded["users"]:
        pid = rnd.choice(list(slug_of))
        for name, extra in (("workspaces", {"notes": "my notes", "draft": "def f(): pass"}), ("code_snapshots", {"code": "x = 1"}),
                            ("attempts", {"outcome": "solved"}), ("tutor_sessions", {"state": "open"}), ("session_states", {"step": 2})):
            await db[name].insert_one({"user_id": user["_id"], "question_id": pid, **extra})
    locked = await db["associations"].find_one({"active": True})
    await db["associations"].update_one({"_id": locked["_id"]}, {"$set": {"frequency": 99.5, "admin_edited": ["frequency"]}})

    learners = await dump(db, LEARNER)
    catalog = await dump(db, CATALOG)
    names = {c["_id"]: c["name"] async for c in db["companies"].find({})}
    rows = newer(seeded["rows"], names, rnd)
    meta = {"source_id": "rehearsal", "source_name": "Invented newer dataset", "license": "Made up for testing",
            "snapshot_date": "2026-12-20", "complete": True}
    staged = await timed("stage", imports.stage(db, rows, [], meta, "rehearsal"))
    shown = await timed("preview", imports.preview(db, staged))
    out["import"] = {"rows": len(rows), "counts": shown["counts"], "warnings": shown["warnings"]}
    checks["staging and preview change nothing live"] = await dump(db, CATALOG) == catalog

    await timed("activate", imports.activate(db, staged["_id"], "rehearsal", confirm=True))
    after = {p["_id"]: p["slug"] async for p in db["problems"].find({})}
    checks["import leaves every learner and admin record unchanged"] = await dump(db, LEARNER) == learners
    checks["no problem is deleted or re-keyed"] = all(after.get(k) == v for k, v in slug_of.items())
    checks["administrator's frequency kept"] = (await db["associations"].find_one({"_id": locked["_id"]}))["frequency"] == 99.5
    checks["admin difficulty kept after import"] = (await db["problems"].find_one({"slug": seeded["edited_slug"]}))["difficulty"] == "HARD"
    checks["retired entries are marked, not deleted"] = await db["associations"].count_documents({"active": False}) > 0 \
        and await db["associations"].count_documents({}) >= len(catalog["associations"])
    again = await imports.preview(db, staged)
    checks["the same data a second time changes nothing"] = not any(again["counts"][k] for k in ("added", "modified", "removed"))

    await timed("import rollback", imports.rollback(db, staged["_id"], "rehearsal"))
    checks["import rollback restores the catalog exactly"] = await dump(db, CATALOG) == catalog
    checks["import rollback leaves learner records unchanged"] = await dump(db, LEARNER) == learners

    for name in ("workspaces", "code_snapshots", "attempts", "tutor_sessions", "session_states"):
        await db[name].delete_many({})  # drop the post-upgrade records so the originals can be compared
    await db["associations"].update_one({"_id": locked["_id"]}, {"$unset": {"admin_edited": ""}})
    await timed("migration rollback", migrate.rollback(db))
    checks["migration rollback restores the original records exactly"] = await dump(db, ("questions", "companies") + LEARNER) == original

    stats = await db.command("dbStats")
    out.update(checks=checks, seconds=timings, data_mb=round(stats["dataSize"] / 1e6))
    await db.client.drop_database(DB)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--uri", default="mongodb://127.0.0.1:27027")
    ap.add_argument("--rows", type=int, default=36000, help="old question documents to invent")
    ap.add_argument("--out", help="also write the result to this file")
    args = ap.parse_args(argv)
    configure(args.uri)
    result = asyncio.run(rehearse(args.rows))
    text = json.dumps(result, indent=2)
    print(text)
    if args.out:
        with open(args.out, "w") as f:
            f.write(text + "\n")
    return 0 if all(result["checks"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
