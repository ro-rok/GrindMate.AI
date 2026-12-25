"""
The question catalog from the command line. Run from fastapi_backend with the usual settings:

    python -m scripts.catalog report                      what the database holds, and duplicates (reads only)
    python -m scripts.catalog diff PATH                   what a file or folder would change (reads only)
    python -m scripts.catalog import PATH --licence TEXT  stage it; add --apply to make it live
    python -m scripts.catalog history | rollback ID
    python -m scripts.catalog sources | check | fetch [ID]

PATH is a CSV, a JSON file, or a folder with one directory per company and one CSV per period.
Writing to a production database needs --production as well.
"""
import argparse
import asyncio
import json
import os
import sys
from collections import Counter

from bson import ObjectId

from app.catalog import imports, parse, sources
from app.catalog.identity import company_slug
from app.config import get_settings
from app.core.errors import AppError
from app.db import get_database

ACTOR = "cli"
WRITES = {"import", "rollback", "fetch", "check"}


def read(path: str, company: str, timeframe: str) -> tuple[list, list, set]:
    scopes: set = set()
    if os.path.isdir(path):
        rows, errors = parse.parse_directory(path, scopes)
    else:
        with open(path, encoding="utf-8", errors="replace", newline="") as handle:
            text = handle.read()
        parser = parse.parse_json if path.lower().endswith(".json") else parse.parse_csv
        rows, errors = parser(text, company, timeframe)
    return rows, errors, scopes


def counts(result: dict) -> dict:
    return {"new_companies": len(result["new_companies"]), "new_problems": len(result["new_problems"]),
            "changed_problems": len(result["problem_updates"]), "added": len(result["added"]), "modified": len(result["modified"]),
            "removed": len(result["removed"]), "unchanged": result["unchanged"], "renamed": result["renamed"],
            "conflicts": result["conflicts"]}


async def report(db) -> dict:
    problems = [p async for p in db["problems"].find({}, {"title": 1, "slug": 1, "leetcode_id": 1, "admin_edited": 1, "removed": 1})]
    companies = [c async for c in db["companies"].find({}, {"name": 1, "slug": 1})]
    known_problems, known_companies = {p["_id"] for p in problems}, {c["_id"] for c in companies}
    active, periods, pairs, orphans = 0, Counter(), set(), 0
    async for a in db["associations"].find({}, {"company_id": 1, "problem_id": 1, "timeframe": 1, "active": 1}):
        orphans += a["problem_id"] not in known_problems or a["company_id"] not in known_companies
        if a.get("active"):
            active += 1
            periods[a["timeframe"]] += 1
            pairs.add((a["company_id"], a["problem_id"]))
    repeated = lambda values: {k: n for k, n in Counter(v for v in values if v).items() if n > 1}
    live = await imports.current(db)
    return {
        "database": db.name,
        "live_source": live and {k: str(live.get(k)) for k in ("source_name", "snapshot_date", "activated_at", "license")},
        "companies": len(companies), "problems": len(problems), "company_problem_pairs": len(pairs),
        "active_entries": active, "by_period": dict(sorted(periods.items())),
        "retired_entries": await db["associations"].count_documents({"active": False}),
        "hidden_problems": sum(bool(p.get("removed")) for p in problems),
        "problems_an_admin_corrected": sum(bool(p.get("admin_edited")) for p in problems),
        "duplicates": {
            "companies_with_one_name": repeated(company_slug(c.get("name", "")) for c in companies),
            "problems_with_one_number": repeated(p.get("leetcode_id") for p in problems),
            "problems_with_one_title": repeated(str(p.get("title", "")).strip().lower() for p in problems),
            "entries_pointing_nowhere": orphans,
        },
    }


async def run(args) -> object:
    db = get_database()
    if args.command == "report":
        return await report(db)
    if args.command == "history":
        return [{"id": str(s["_id"]), **{k: str(s.get(k)) for k in ("status", "source_name", "snapshot_date", "row_count", "activated_at")}}
                async for s in db["dataset_snapshots"].find({}, sort=[("created_at", -1)], limit=30)]
    if args.command == "sources":
        return [{"id": s.id, "repo": s.repo, "approved": s.approved, "license": s.license} for s in sources.registry().values()]
    if args.command == "check":
        return [{"id": s.id, **{k: str(v) for k, v in (await sources.check(db, s)).items() if k != "_id"}}
                for s in sources.registry().values() if s.approved] or "No source is approved, so nothing was checked."
    if args.command == "diff":
        rows, errors, scopes = read(args.path, args.company, args.timeframe)
        rows, duplicates = imports.dedupe(rows)
        result = await imports.plan(db, rows, args.partial, sorted(scopes), args.complete)
        return {"rows": len(rows), "duplicate_rows": duplicates, "rejected_rows": len(errors), **counts(result), "first_errors": errors[:10]}
    if args.command == "rollback":
        done = await imports.rollback(db, ObjectId(args.import_id), ACTOR)
        return {"import": args.import_id, "status": done["status"]}
    if args.command == "fetch":
        snapshot, head = await sources.fetch(db, args.source_id, None, ACTOR, args.force)
        if not snapshot:
            return f"Already current: the live data is commit {head['sha'][:10]}, dated {head['date']}."
    else:
        rows, errors, scopes = read(args.path, args.company, args.timeframe)
        snapshot = await imports.stage(db, rows, errors, {
            "source_name": args.source_name, "source_url": args.source_url, "license": args.licence,
            "snapshot_date": args.date, "partial": args.partial, "complete": args.complete}, ACTOR, scopes=scopes)
    out = {"import": str(snapshot["_id"]), "status": snapshot["status"]}
    if snapshot["status"] == "pending":
        out.update(await imports.preview(db, snapshot))
        out.pop("samples")
        if args.apply:
            out["status"] = (await imports.activate(db, snapshot["_id"], ACTOR, args.confirm))["status"]
    return out


def arguments(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m scripts.catalog", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--production", action="store_true", help="allow writing when APP_ENV is production")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("report", "history", "sources", "check"):
        sub.add_parser(name)
    sub.add_parser("rollback").add_argument("import_id")
    fetch = sub.add_parser("fetch")
    fetch.add_argument("source_id", nargs="?")
    fetch.add_argument("--force", action="store_true")
    for command in (sub.add_parser("diff"), sub.add_parser("import")):
        command.add_argument("path")
        command.add_argument("--company", default="", help="for a single file without a company column")
        command.add_argument("--timeframe", default="")
        command.add_argument("--partial", action="store_true", help="remove nothing")
        command.add_argument("--complete", action="store_true", help="this is the whole catalog")
    load = sub.choices["import"]
    load.add_argument("--licence", required=True, help="what allows this data to be used here")
    load.add_argument("--source-name", default="Command line import")
    load.add_argument("--source-url", default="")
    load.add_argument("--date", help="YYYY-MM-DD the data describes")
    for command in (load, fetch):
        command.add_argument("--apply", action="store_true")
        command.add_argument("--confirm", action="store_true", help="go ahead despite warnings")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = arguments(argv)
    if args.command in WRITES and get_settings().app_env == "production" and not args.production:
        print("This is a production database. Add --production if you mean it.", file=sys.stderr)
        return 2
    try:
        print(json.dumps(asyncio.run(run(args)), indent=2, default=str))
    except (AppError, OSError, ValueError) as exc:
        print(getattr(exc, "message", str(exc)), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
