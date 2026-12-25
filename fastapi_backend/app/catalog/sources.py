"""
Outside places the catalog can be read from.

A source is only fetched once someone has recorded what permits its use: a non-empty `permission`
in DATASET_SOURCES. None of the built-in candidates states a licence, so none is approved by
default. Repository names come from server settings, never from a request, and downloads are
size-capped and read in memory (nothing is unpacked). See docs/DATASET_PROVENANCE.md.
"""
import io
import json
import logging
import posixpath
import re
import tarfile
from datetime import timedelta

import httpx
from pydantic import BaseModel, Field, ValidationError

from ..config import get_settings
from ..core.clock import aware, utcnow
from ..core.errors import AppError
from . import imports
from .identity import company_slug
from .parse import MAX_ROWS, TIMEFRAME_FILES, has_columns, parse_csv

log = logging.getLogger(__name__)

MAX_DOWNLOAD = 40_000_000
MAX_FILE = 5_000_000
CHECK_EVERY = timedelta(hours=24)


class Source(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_-]{1,40}$")
    repo: str = Field(pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
    license: str = "No licence stated by the source"
    permission: str = ""  # who allows this use, and where that is written down

    @property
    def approved(self) -> bool:
        return bool(self.permission.strip())


CANDIDATES = (
    Source(id="liquidslr", repo="liquidslr/leetcode-company-wise-problems"),
    Source(id="snehasishroy", repo="snehasishroy/leetcode-companywise-interview-questions"),
)


def registry() -> dict[str, Source]:
    """The candidates, with whatever DATASET_SOURCES adds or says about them."""
    found = {s.id: s for s in CANDIDATES}
    text = get_settings().dataset_sources.strip()
    if not text:
        return found
    try:
        for entry in json.loads(text):
            base = found.get(entry.get("id"))
            source = Source(**{**(base.model_dump() if base else {}), **entry})
            found[source.id] = source
    except (ValueError, TypeError, AttributeError, ValidationError):
        log.error("DATASET_SOURCES is not a JSON list of sources; no source is approved")
        return {s.id: s for s in CANDIDATES}
    return found


def require_approved(source_id: str | None = None) -> Source:
    """The named source, or the first approved one."""
    sources = registry()
    if source_id is None:
        source = next((s for s in sources.values() if s.approved), None)
    else:
        source = sources.get(source_id)
        if not source:
            raise AppError(404, "Unknown dataset source")
    if not source or not source.approved:
        raise AppError(403, "No permission to use this source is recorded, so nothing was fetched. "
                            "Record it in DATASET_SOURCES, or upload data you may use.", code="source_not_approved")
    return source


async def latest_commit(source: Source) -> dict:
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=False) as client:
            response = await client.get(f"https://api.github.com/repos/{source.repo}/commits", params={"per_page": 1},
                                        headers={"Accept": "application/vnd.github+json", "User-Agent": "GrindMate"})
        response.raise_for_status()
        head = response.json()[0]
        # The date the data was committed, which is not the date anyone fetched or built anything.
        return {"sha": head["sha"], "date": head["commit"]["committer"]["date"][:10]}
    except (httpx.HTTPError, ValueError, LookupError, TypeError):
        raise AppError(502, "Could not reach the dataset source.", code="source_unreachable")


async def download(source: Source, sha: str) -> bytes:
    url = f"https://codeload.github.com/{source.repo}/tar.gz/{sha}"
    chunks, size = [], 0
    try:
        async with httpx.AsyncClient(timeout=120.0, follow_redirects=False) as client:
            async with client.stream("GET", url) as response:
                response.raise_for_status()
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > MAX_DOWNLOAD:
                        raise AppError(502, "The source is larger than expected, so it was not read.", code="source_too_large")
                    chunks.append(chunk)
    except httpx.HTTPError:
        raise AppError(502, "Could not download from the dataset source.", code="source_unreachable")
    return b"".join(chunks)


def rows_from_archive(data: bytes, only_company: str | None = None, scopes: set | None = None) -> tuple[list, list]:
    """`scopes` collects every (company, period) list that was read, including empty ones."""
    rows, errors = [], []
    wanted = company_slug(only_company) if only_company else None
    try:
        archive = tarfile.open(fileobj=io.BytesIO(data), mode="r:gz")
    except tarfile.TarError:
        raise AppError(502, "The download was not a readable archive.", code="source_invalid")
    with archive:
        for member in archive:
            parts = posixpath.normpath(member.name).split("/")
            if len(parts) != 3 or not member.isreg() or member.size > MAX_FILE:
                continue
            _, company, name = parts
            timeframe = TIMEFRAME_FILES.get(name.lower())
            if not timeframe or not re.search(r"\w", company) or (wanted and company_slug(company) != wanted):
                continue
            text = archive.extractfile(member).read().decode("utf-8", errors="replace")
            if scopes is not None and has_columns(text):
                scopes.add((company, timeframe))
            found, problems = parse_csv(text, company, timeframe)
            rows += found
            errors += [{"where": f"{company}/{name} {e['where']}", "message": e["message"]} for e in problems]
            if len(rows) > MAX_ROWS:
                raise AppError(502, "The source has more rows than expected.", code="source_too_large")
    return rows, errors


async def fetch(db, source_id: str | None, company: str | None, actor: str, force: bool = False) -> tuple[dict | None, dict]:
    """(staged snapshot, commit). No snapshot when the live data already is this commit."""
    source = require_approved(source_id)
    head = await latest_commit(source)
    live = await imports.current(db)
    if not company and not force and live and (live.get("source_id"), live.get("commit")) == (source.id, head["sha"]):
        return None, head
    scopes: set = set()
    rows, errors = rows_from_archive(await download(source, head["sha"]), company, scopes)
    snapshot = await imports.stage(db, rows, errors, {
        "source_id": source.id, "source_name": source.repo, "commit": head["sha"],
        "source_url": f"https://github.com/{source.repo}/tree/{head['sha']}", "license": source.license,
        "permission": source.permission, "snapshot_date": head["date"], "complete": not company}, actor, scopes=scopes)
    return snapshot, head


async def check(db, source: Source) -> dict:
    """Ask an approved source what its newest data is. Downloads nothing and imports nothing."""
    found = {"checked_at": utcnow(), "error": None}
    try:
        found.update(await latest_commit(source))
    except AppError as exc:
        found["error"] = exc.message
    await db["source_checks"].update_one({"_id": source.id}, {"$set": found}, upsert=True)
    return await db["source_checks"].find_one({"_id": source.id})


async def overview(db) -> list[dict]:
    """Every configured source. Approved ones are re-checked if the last check is a day old."""
    live, out = await imports.current(db), []
    for source in registry().values():
        seen = await db["source_checks"].find_one({"_id": source.id}) or {}
        if source.approved and (not seen or aware(seen["checked_at"]) < utcnow() - CHECK_EVERY):
            seen = await check(db, source)
        imported = live.get("commit") if live and live.get("source_id") == source.id else None
        out.append({"id": source.id, "repo": source.repo, "license": source.license, "approved": source.approved,
                    "permission": source.permission, "latest_date": seen.get("date"), "checked_at": seen.get("checked_at"),
                    "error": seen.get("error"), "update_available": bool(source.approved and seen.get("sha") and seen["sha"] != imported)})
    return out
