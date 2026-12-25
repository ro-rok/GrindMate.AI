from fastapi import APIRouter, Depends

from ..catalog import imports, store
from ..db import get_database
from ..auth import OptionalCurrentUser
from ..models.question import topics_to_text

router = APIRouter(tags=["companies"])


def public(company: dict) -> dict:
    return {"id": str(company["_id"]), "name": company.get("name", ""),
            "slug": company.get("slug") or store.company_slug(company.get("name", "")), "legacy_id": company.get("legacy_id")}


@router.get("/companies")
@router.get("/companies.json")
async def list_companies(db=Depends(get_database)):
    return [public(c) async for c in db["companies"].find({}, sort=[("name", 1)])]


@router.get("/catalog/status")
async def catalog_status(db=Depends(get_database)):
    """Where the lists came from and how old they are. Shown beside company frequencies."""
    return await imports.status(db)


@router.get("/companies/{company_identifier}")
async def get_company(company_identifier: str, current_user: OptionalCurrentUser, db=Depends(get_database)):
    """The company, how many different problems each period lists, and totals that count each problem once."""
    company = await store.require_company(db, company_identifier)
    periods: dict = {}
    async for a in db["associations"].find({"company_id": company["_id"], "active": True}, {"problem_id": 1, "timeframe": 1}):
        periods.setdefault(a["timeframe"], set()).add(a["problem_id"])
    listed = set().union(*periods.values())
    hidden = {p["_id"] async for p in db["problems"].find({"_id": {"$in": list(listed)}, "removed": True}, {"_id": 1})}
    listed -= hidden
    solved = await store.solved_ids(db, current_user.id if current_user else None)
    return {**public(company), "problems": len(listed), "solved": sum(str(i) in solved for i in listed),
            "timeframes": {k: len(v - hidden) for k, v in periods.items()}}


@router.get("/companies/{company_identifier}/topics")
async def company_topics(company_identifier: str, db=Depends(get_database)):
    company = await store.require_company(db, company_identifier)
    rows = await store.company_rows(db, company["_id"])
    return sorted({t.strip() for r in rows for t in (topics_to_text(r["topics"]) or "").split(",") if t.strip()})
