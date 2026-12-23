from fastapi import APIRouter, Depends

from ..catalog import imports, store
from ..db import get_database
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
async def get_company(company_identifier: str, db=Depends(get_database)):
    return public(await store.require_company(db, company_identifier))


@router.get("/companies/{company_identifier}/topics")
async def company_topics(company_identifier: str, db=Depends(get_database)):
    company = await store.require_company(db, company_identifier)
    rows = await store.company_rows(db, company["_id"])
    return sorted({t.strip() for r in rows for t in (topics_to_text(r["topics"]) or "").split(",") if t.strip()})
