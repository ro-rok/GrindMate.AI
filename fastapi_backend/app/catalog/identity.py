"""One problem has one identity, whichever company list or timeframe it appears in."""
import re
from typing import Any

# Stored keys predate their names: the source's "three months" list is 60_days and "six months" is 90_days.
TIMEFRAMES = {"30_days": "Last 30 days", "60_days": "Last 3 months", "90_days": "Last 6 months",
              "more_than_six_months": "More than 6 months ago", "all_time": "All reports"}
DIFFICULTIES = ("EASY", "MEDIUM", "HARD")


def slugify(title: str) -> str:
    slug = re.sub(r"[^\w\s-]", "", (title or "").lower())
    return re.sub(r"[-\s]+", "-", slug).strip("-")


def slug_from_link(link: str | None) -> str | None:
    match = re.search(r"leetcode\.(?:com|cn)/problems/([a-z0-9\-]+)", (link or "").lower())
    return match.group(1) if match else None


def problem_slug(row: dict) -> str | None:
    return slug_from_link(row.get("link")) or (row.get("titleSlug") or "").strip().lower() or slugify(row.get("title", "")) or None


def company_slug(name: str) -> str:
    return slugify(name.replace("&", " and ")) or "company"


def as_percent(value: Any) -> float | None:
    """
    Acceptance rates arrive as "57.8%", 57.8, 0.578, or (in one community source) 0.00578.
    All are stored as a percentage; None when it cannot be read.
    """
    if value is None or value == "":
        return None
    try:
        text = str(value).strip()
        number = float(text.rstrip("%"))
    except ValueError:
        return None
    if number < 0 or number > 100:
        return None
    if text.endswith("%") or number > 1 or number == 0:
        return round(number, 2)
    # No problem is accepted less than 1% of the time, so a tiny value was divided by 100 twice.
    return round(number * (10_000 if number <= 0.01 else 100), 2)


def as_number(value: Any) -> float | None:
    try:
        number = float(str(value).strip().rstrip("%"))
    except (ValueError, TypeError):
        return None
    return number if 0 <= number < 1e9 else None
