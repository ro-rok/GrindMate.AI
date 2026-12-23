"""
The one outside source an admin can pull from. The repository name comes from server settings,
never from a request, and the download is size-capped and read in memory (nothing is unpacked).
The source states no licence: see docs/DATASET_PROVENANCE.md before relying on it.
"""
import io
import posixpath
import re
import tarfile

import httpx

from ..config import get_settings
from ..core.errors import AppError
from .identity import company_slug
from .parse import MAX_ROWS, TIMEFRAME_FILES, parse_csv

MAX_DOWNLOAD = 40_000_000
MAX_FILE = 5_000_000


def _repo() -> str:
    repo = get_settings().dataset_source_repo
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo or ""):
        raise AppError(503, "No dataset source is configured. Upload a file instead.", code="no_source")
    return repo


async def latest_commit() -> dict:
    repo = _repo()
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=False) as client:
            response = await client.get(f"https://api.github.com/repos/{repo}/commits", params={"per_page": 1},
                                        headers={"Accept": "application/vnd.github+json", "User-Agent": "GrindMate"})
        response.raise_for_status()
        head = response.json()[0]
        return {"repo": repo, "sha": head["sha"], "date": head["commit"]["committer"]["date"][:10]}
    except (httpx.HTTPError, ValueError, LookupError, TypeError):
        raise AppError(502, "Could not reach the dataset source.", code="source_unreachable")


async def download(sha: str) -> bytes:
    url = f"https://codeload.github.com/{_repo()}/tar.gz/{sha}"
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


def rows_from_archive(data: bytes, only_company: str | None = None) -> tuple[list, list]:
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
            if not timeframe or (wanted and company_slug(company) != wanted):
                continue
            text = archive.extractfile(member).read().decode("utf-8", errors="replace")
            found, problems = parse_csv(text, company, timeframe)
            rows += found
            errors += [{"where": f"{company}/{name} {e['where']}", "message": e["message"]} for e in problems]
            if len(rows) > MAX_ROWS:
                raise AppError(502, "The source has more rows than expected.", code="source_too_large")
    return rows, errors
