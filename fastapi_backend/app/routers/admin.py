"""
Catalog imports and corrections. Every change is staged, previewed and then approved;
nothing here applies outside data in a single step.
"""
import re

from bson import ObjectId
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from ..auth import AdminUser
from ..catalog import imports, parse, sources, store
from ..catalog.identity import DIFFICULTIES, TIMEFRAMES, as_percent, company_slug
from ..core.clock import aware, utcnow
from ..core.errors import AppError, oid
from ..db import get_database
from ..models.question import topics_to_text
from ..services.audit_logger_service import get_audit_logger_service
from ..services.parser_service import get_parser_service
from ..services.pattern_service import get_pattern_service

router = APIRouter(prefix="/api/admin", tags=["admin"])
MAX_UPLOAD = 6_000_000


class Upload(BaseModel):
    format: str = Field(pattern="^(csv|json)$")
    content: str = Field(min_length=1, max_length=MAX_UPLOAD)
    company: str = Field(default="", max_length=80)
    timeframe: str = Field(default="", max_length=40)
    source_name: str = Field(default="", max_length=120)
    source_url: str = Field(default="", max_length=300)
    license: str = Field(min_length=3, max_length=200)  # what allows this data to be used here
    snapshot_date: str | None = None
    partial: bool = False


class FetchRequest(BaseModel):
    company: str | None = Field(default=None, max_length=80)
    source_id: str | None = Field(default=None, max_length=40)
    force: bool = False


class Decision(BaseModel):
    confirm: bool = False


class PasteList(BaseModel):
    raw: str = Field(max_length=2_200_000)
    list_name: str = Field(default="Pasted list", max_length=100)
    source: str = Field(default="leetcode_favorites", max_length=60)


class PasteCompany(BaseModel):
    raw: str = Field(max_length=2_200_000)
    company_id: str
    timeframe: str = Field(max_length=40)
    exclude_solved: bool = False


class ProblemEdit(BaseModel):
    difficulty: str | None = None
    topics: list[dict[str, str]] | str | None = None
    frequency: float | None = Field(default=None, ge=0, le=1_000_000)
    acceptance_rate: float | None = Field(default=None, ge=0, le=100)


async def audit(db, admin, action: str, metadata: dict, request: Request) -> None:
    await get_audit_logger_service(db).log_action(str(admin.id), admin.email, action, metadata, request)


def snapshot_public(s: dict) -> dict:
    keys = ("status", "source_name", "source_url", "license", "snapshot_date", "row_count", "duplicate_count",
            "error_count", "created_at", "activated_at", "rolled_back_at", "kind", "partial", "complete", "source_id",
            "commit", "permission", "retrieved_at", "pruned")
    return {"id": str(s["_id"]), **{k: s.get(k) for k in keys}}


async def _staged(db, admin, request, rows, errors, meta) -> dict:
    snapshot = await imports.stage(db, rows, errors, meta, str(admin.id))
    preview = await imports.preview(db, snapshot)
    await audit(db, admin, "import_preview", {"import_id": str(snapshot["_id"]), **preview["counts"]}, request)
    return {"import": snapshot_public(snapshot), **preview}


# ---- the catalog and its imports ----

@router.get("/catalog/status")
async def catalog_status(admin: AdminUser, db=Depends(get_database)):
    return await imports.status(db)


@router.get("/catalog/sources")
async def list_sources(admin: AdminUser, db=Depends(get_database)):
    return {"sources": await sources.overview(db)}


@router.post("/catalog/sources/{source_id}/check")
async def check_source(source_id: str, admin: AdminUser, db=Depends(get_database)):
    await sources.check(db, sources.require_approved(source_id))
    return {"sources": await sources.overview(db)}


@router.get("/catalog/imports")
async def history(admin: AdminUser, db=Depends(get_database)):
    rows = await db["dataset_snapshots"].find({}, {"errors": 0}).sort("created_at", -1).limit(50).to_list(length=50)
    return {"imports": [snapshot_public(r) for r in rows]}


@router.post("/catalog/imports")
async def upload(body: Upload, admin: AdminUser, request: Request, db=Depends(get_database)):
    parser = parse.parse_csv if body.format == "csv" else parse.parse_json
    rows, errors = parser(body.content, body.company, body.timeframe)
    return await _staged(db, admin, request, rows, errors, {
        "source_name": body.source_name, "source_url": body.source_url, "license": body.license,
        "snapshot_date": body.snapshot_date, "partial": body.partial})


@router.post("/catalog/fetch-source")
async def fetch_source(body: FetchRequest, admin: AdminUser, request: Request, db=Depends(get_database)):
    snapshot, head = await sources.fetch(db, body.source_id, body.company, str(admin.id), body.force)
    if not snapshot:
        return {"current": True, "snapshot_date": head["date"], "import": None, "counts": {}}
    preview = await imports.preview(db, snapshot) if snapshot["status"] == "pending" else {"counts": {}}
    await audit(db, admin, "import_preview", {"import_id": str(snapshot["_id"]), **preview["counts"]}, request)
    return {"import": snapshot_public(snapshot), **preview}


@router.get("/catalog/imports/{older_id}/compare/{newer_id}")
async def compare_imports(older_id: str, newer_id: str, admin: AdminUser, db=Depends(get_database)):
    pair = []
    for value in (older_id, newer_id):
        snapshot = await db["dataset_snapshots"].find_one({"_id": oid(value)})
        if not snapshot:
            raise AppError(404, "Import not found")
        pair.append(snapshot)
    return {"older": snapshot_public(pair[0]), "newer": snapshot_public(pair[1]), "changes": await imports.compare(db, *pair)}


@router.get("/catalog/imports/{import_id}")
async def show_import(import_id: str, admin: AdminUser, db=Depends(get_database)):
    snapshot = await db["dataset_snapshots"].find_one({"_id": oid(import_id)})
    if not snapshot:
        raise AppError(404, "Import not found")
    detail = await imports.preview(db, snapshot) if snapshot["status"] == "pending" else {}
    return {"import": snapshot_public(snapshot), "errors": snapshot.get("errors", [])[:100], **detail}


@router.post("/catalog/imports/{import_id}/{action}")
async def decide(import_id: str, action: str, admin: AdminUser, request: Request, body: Decision | None = None,
                 db=Depends(get_database)):
    snapshot_id = oid(import_id)
    if action == "activate":
        snapshot = await imports.activate(db, snapshot_id, str(admin.id), bool(body and body.confirm))
    elif action == "rollback":
        snapshot = await imports.rollback(db, snapshot_id, str(admin.id))
    elif action == "reject":
        await imports.reject(db, snapshot_id)
        snapshot = await db["dataset_snapshots"].find_one({"_id": snapshot_id})
    else:
        raise AppError(404, "Unknown action")
    await audit(db, admin, {"activate": "import_commit", "rollback": "import_rollback", "reject": "import_reject"}[action],
                {"import_id": import_id}, request)
    return {"import": snapshot_public(snapshot)}


# ---- older routes, kept for the web app's admin screens ----

def _paste_rows(raw: str, company: str, timeframe: str, exclude_solved: bool = False) -> tuple[list, list]:
    """A response copied from LeetCode's own list pages, pasted by the admin."""
    parsed = get_parser_service().parse(raw)
    if not parsed.success:
        raise AppError(400, f"{parsed.error}. {parsed.hint or ''}".strip(), code="parse")
    rows, errors = [], []
    for number, item in enumerate(parsed.questions or [], start=1):
        if not isinstance(item, dict):
            continue
        if exclude_solved and str(item.get("status", "")).upper() == "SOLVED":
            continue
        record = {"title": item.get("title"), "titleslug": item.get("titleSlug"), "difficulty": item.get("difficulty"),
                  "frequency": item.get("frequency"), "topics": item.get("topicTags") or ""}
        if item.get("acRate") is not None:
            record["acceptance rate"] = item["acRate"]
        row = parse.row_from(record, errors, f"item {number}", company or "-", timeframe or "all_time")
        if row:
            row["company"] = company
            rows.append(row)
    return rows, errors


async def _paste(db, admin, request, raw, company, timeframe, label, commit, exclude_solved=False) -> dict:
    rows, errors = _paste_rows(raw, company, timeframe, exclude_solved)
    meta = {"source_name": label, "license": "Pasted by an admin", "partial": True}
    snapshot = await imports.stage(db, rows, errors, meta, str(admin.id))
    preview = await imports.preview(db, snapshot) if snapshot["status"] == "pending" else {"counts": {}}
    c = preview["counts"]
    counts = {"total": snapshot["row_count"], "would_create": c.get("new_problems", 0) + max(0, c.get("added", 0) - c.get("new_problems", 0)),
              "would_update": c.get("changed_problems", 0) + c.get("modified", 0), "would_skip": c.get("unchanged", 0),
              "invalid": snapshot["error_count"]}
    if commit:
        await imports.activate(db, snapshot["_id"], str(admin.id), confirm=True)
        counts = {"created": counts["would_create"], "updated": counts["would_update"], "skipped": counts["would_skip"],
                  "invalid": counts["invalid"]}
    await audit(db, admin, "import_commit" if commit else "import_preview", {"import_id": str(snapshot["_id"]), **counts}, request)
    return {"counts": counts, "import_id": str(snapshot["_id"]), "duplicates": [], "sample": rows[:10],
            "errors": errors[:50]}


@router.post("/import/graphql-dump/{step}")
async def paste_list(step: str, body: PasteList, admin: AdminUser, request: Request, db=Depends(get_database)):
    if step not in ("preview", "commit"):
        raise AppError(404, "Unknown action")
    return await _paste(db, admin, request, body.raw, "", "all_time", body.list_name, step == "commit")


@router.post("/import/graphql-dump/company-{step}")
async def paste_company(step: str, body: PasteCompany, admin: AdminUser, request: Request, db=Depends(get_database)):
    if step not in ("preview", "commit"):
        raise AppError(404, "Unknown action")
    if body.timeframe not in TIMEFRAMES:
        raise AppError(400, "Unknown timeframe")
    company = await store.require_company(db, body.company_id)
    return await _paste(db, admin, request, body.raw, company["name"], body.timeframe,
                        f"Pasted {company['name']} list", step == "commit", body.exclude_solved)


@router.post("/companies/{company_id}/refresh")
async def refresh_company(company_id: str, admin: AdminUser, request: Request, db=Depends(get_database)):
    """Stages the company's latest lists. They go live when the import is approved."""
    company = await store.require_company(db, company_id)
    out = await fetch_source(FetchRequest(company=company["name"]), admin, request, db)
    return {"company_id": str(company["_id"]), "company_name": company["name"], "import": out["import"],
            "counts": out["counts"], "needs_approval": bool(out["import"]) and out["import"]["status"] == "pending"}


@router.post("/companies/populate-all")
async def populate_all(admin: AdminUser, request: Request, db=Depends(get_database)):
    """Stages every company from the source in one import, for approval."""
    out = await fetch_source(FetchRequest(), admin, request, db)
    total = await db["companies"].count_documents({})
    return {"total_companies": total, "completed": 0, "failed": 0, "results": [], "import": out["import"],
            "counts": out["counts"], "needs_approval": bool(out["import"]) and out["import"]["status"] == "pending"}


# ---- corrections ----

def _problem_row(problem: dict, links: list) -> dict:
    # Frequency belongs to one company's list, so it is only editable when there is just one.
    single = links[0] if len(links) == 1 else {}
    rate = next((a.get("acceptance_rate") for a in links if a.get("acceptance_rate") is not None), None)
    return {**store.row_of(problem), "frequency": single.get("frequency"), "acceptance_rate": rate,
            "companies": len({a["company_id"] for a in links}), "admin_edited": problem.get("admin_edited") or []}


@router.get("/questions")
async def list_problems(admin: AdminUser, q: str | None = Query(None, max_length=100), difficulty: str | None = None,
                        paidOnly: str | None = None, status: str | None = None, source_name: str | None = Query(None, alias="source"),
                        page: int = Query(1, ge=1), limit: int = Query(50, ge=1, le=100), db=Depends(get_database)):
    query: dict = {}
    if q:
        pattern = {"$regex": re.escape(q), "$options": "i"}
        query["$or"] = [{"title": pattern}, {"slug": pattern}, {"link": pattern}]
    if difficulty:
        query["difficulty"] = difficulty.upper()
    if source_name:
        query["source"] = source_name
    if status in ("removed", "active"):
        query["removed"] = status == "removed"
    total = await db["problems"].count_documents(query)
    rows = await db["problems"].find(query, {"statement_html": 0, "code_snippets": 0}).sort("title", 1) \
        .skip((page - 1) * limit).limit(limit).to_list(length=limit)
    links: dict = {}
    async for a in db["associations"].find({"problem_id": {"$in": [r["_id"] for r in rows]}, "active": True}):
        links.setdefault(a["problem_id"], []).append(a)
    return {"questions": [_problem_row(r, links.get(r["_id"], [])) for r in rows],
            "pagination": {"page": page, "limit": limit, "total": total, "pages": (total + limit - 1) // limit}}


@router.patch("/questions/{problem_ref}")
async def edit_problem(problem_ref: str, body: ProblemEdit, admin: AdminUser, request: Request, db=Depends(get_database)):
    problem = await store.require_problem(db, problem_ref)
    links = [a async for a in db["associations"].find({"problem_id": problem["_id"], "active": True})]
    changes, edited = {}, set(problem.get("admin_edited") or [])
    if body.difficulty is not None:
        difficulty = body.difficulty.upper()
        if difficulty not in DIFFICULTIES:
            raise AppError(422, "Difficulty must be easy, medium or hard")
        if difficulty != problem.get("difficulty"):
            changes["difficulty"] = difficulty
            edited.add("difficulty")
    if body.topics is not None:
        topics = topics_to_text(body.topics)[:500]
        if topics != topics_to_text(problem.get("topics")):
            changes.update(topics=topics, patterns=get_pattern_service().derive_patterns(topics))
            edited.add("topics")
    link_changes = {}
    if body.acceptance_rate is not None:
        link_changes["acceptance_rate"] = as_percent(body.acceptance_rate)
    if body.frequency is not None and len(links) == 1:
        link_changes["frequency"] = body.frequency
    if not changes and not link_changes:
        return {"success": True, "question": _problem_row(problem, links)}
    await db["problems"].update_one({"_id": problem["_id"]}, {"$set": {**changes, "admin_edited": sorted(edited), "updated_at": utcnow()}})
    if link_changes:
        await db["associations"].update_many(  # remembered, so that the next import does not undo it
            {"problem_id": problem["_id"]},
            {"$set": {**link_changes, "updated_at": utcnow()}, "$addToSet": {"admin_edited": {"$each": sorted(link_changes)}}})
    await audit(db, admin, "question_edit", {"problem_id": str(problem["_id"]), "fields": sorted({*changes, *link_changes})}, request)
    fresh = await db["problems"].find_one({"_id": problem["_id"]})
    links = [a async for a in db["associations"].find({"problem_id": problem["_id"], "active": True})]
    return {"success": True, "question": _problem_row(fresh, links)}


@router.post("/questions/{problem_ref}/mark-removed")
async def mark_removed(problem_ref: str, admin: AdminUser, request: Request, db=Depends(get_database)):
    return await _set_removed(db, admin, request, problem_ref, True)


@router.post("/questions/{problem_ref}/unremove")
async def unremove(problem_ref: str, admin: AdminUser, request: Request, db=Depends(get_database)):
    return await _set_removed(db, admin, request, problem_ref, False)


async def _set_removed(db, admin, request, ref: str, removed: bool) -> dict:
    problem = await store.require_problem(db, ref)
    await db["problems"].update_one({"_id": problem["_id"]}, {
        "$set": {"removed": removed, "updated_at": utcnow()}, "$addToSet": {"admin_edited": "removed"}})
    await audit(db, admin, "question_removed" if removed else "question_restored", {"problem_id": str(problem["_id"])}, request)
    return {"success": True, "removed": removed}


@router.post("/migrate/slugs")
async def fill_slugs(admin: AdminUser, request: Request, db=Depends(get_database)):
    updated = 0
    async for company in db["companies"].find({"slug": {"$in": [None, ""]}}):
        await db["companies"].update_one({"_id": company["_id"]}, {"$set": {"slug": company_slug(company.get("name", ""))}})
        updated += 1
    await audit(db, admin, "slug_migration", {"companies_updated": updated}, request)
    return {"success": True, "message": "Addresses added", "companies_updated": updated, "questions_updated": 0,
            "companies_skipped": 0, "questions_skipped": 0, "errors": []}


@router.get("/audit-logs")
async def audit_logs(admin: AdminUser, action: str | None = Query(None, max_length=60), actor: str | None = Query(None, max_length=120),
                     start_date: str | None = None, end_date: str | None = None, page: int = Query(1, ge=1),
                     limit: int = Query(50, ge=1, le=100), db=Depends(get_database)):
    from datetime import datetime

    query: dict = {}
    if action:
        query["action"] = action
    if actor:
        query["$or"] = [{"actor_user_id": actor}, {"actor_email": {"$regex": re.escape(actor), "$options": "i"}}]
    for name, value, op in (("start_date", start_date, "$gte"), ("end_date", end_date, "$lte")):
        if value:
            try:
                query.setdefault("timestamp", {})[op] = aware(datetime.fromisoformat(value.replace("Z", "+00:00")))
            except ValueError:
                raise AppError(400, f"Invalid {name} format. Use ISO format.")
    total = await db["admin_audit_logs"].count_documents(query)
    logs = []
    async for doc in db["admin_audit_logs"].find(query).sort("timestamp", -1).skip((page - 1) * limit).limit(limit):
        doc["id"] = str(doc.pop("_id"))
        logs.append({k: str(v) if isinstance(v, ObjectId) else v for k, v in doc.items()})
    return {"logs": logs, "pagination": {"page": page, "limit": limit, "total": total, "pages": (total + limit - 1) // limit}}
