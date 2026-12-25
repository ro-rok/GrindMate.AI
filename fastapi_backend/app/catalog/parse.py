"""
Turn uploaded files into catalog rows. Every value is untrusted: it is length-limited, typed,
and links are rebuilt from the slug so an import cannot plant an arbitrary address.
"""
import csv
import io
import json
import os

from .identity import DIFFICULTIES, TIMEFRAMES, as_number, as_percent, problem_slug, slug_from_link

MAX_ROWS = 100_000
TIMEFRAME_FILES = {
    "thirty-days.csv": "30_days", "three-months.csv": "60_days", "six-months.csv": "90_days",
    "more-than-six-months.csv": "more_than_six_months", "all.csv": "all_time",
    "1. thirty days.csv": "30_days", "2. three months.csv": "60_days", "3. six months.csv": "90_days",
    "4. more than six months.csv": "more_than_six_months", "5. all.csv": "all_time",
}
# Column names in the two community layouts and in our own template.
ALIASES = {
    "company": ("company",), "timeframe": ("timeframe",), "title": ("title",), "difficulty": ("difficulty",),
    "link": ("url", "link"), "frequency": ("frequency %", "frequency"), "acceptance": ("acceptance %", "acceptance rate", "acceptance_rate"),
    "topics": ("topics",),
    "leetcode_id": ("leetcode_id", "frontendquestionid", "id"),
}
REQUIRED = ("title", "difficulty")


def clean(value, limit: int = 300) -> str:
    text = "" if value is None else str(value)
    return "".join(ch for ch in text if ch >= " ").strip()[:limit]


def row_from(record: dict, errors: list, where: str, company: str = "", timeframe: str = "") -> dict | None:
    lower = {str(k).strip().lower(): v for k, v in record.items() if k is not None}
    get = lambda field: next((lower[a] for a in ALIASES[field] if lower.get(a) not in (None, "")), "")
    company = clean(get("company") or company, 80)
    timeframe = clean(get("timeframe") or timeframe, 40) or "all_time"
    title = clean(get("title"))
    difficulty = clean(get("difficulty"), 10).upper()
    link = clean(get("link"), 400)
    slug = problem_slug({"link": link, "title": title, "titleSlug": clean(lower.get("titleslug") or lower.get("slug"), 200)})
    problems = []
    if not company:
        problems.append("no company")
    if timeframe not in TIMEFRAMES:
        problems.append(f"unknown timeframe {timeframe!r}")
    if not title:
        problems.append("no title")
    if difficulty not in DIFFICULTIES:
        problems.append(f"unknown difficulty {difficulty!r}")
    if not slug:
        problems.append("no link or slug")
    if link and not slug_from_link(link):
        problems.append("link is not a LeetCode problem address")
    if problems:
        errors.append({"where": where, "message": "; ".join(problems)})
        return None
    topics = lower.get("topics") or ""
    if isinstance(topics, list):
        topics = ", ".join(clean(t.get("name") if isinstance(t, dict) else t, 60) for t in topics)
    number = clean(get("leetcode_id"), 10)
    return {
        "leetcode_id": int(number) if number.isdigit() and 0 < int(number) < 100_000 else None,
        "company": company, "timeframe": timeframe, "slug": slug, "title": title, "difficulty": difficulty,
        "link": f"https://leetcode.com/problems/{slug}/",
        "frequency": as_number(get("frequency")), "acceptance_rate": as_percent(get("acceptance")),
        "topics": clean(topics, 500),
    }


def missing_columns(text: str) -> list[str]:
    header = next(csv.reader(io.StringIO(text.lstrip("\ufeff"))), [])
    names = {str(h).strip().lower() for h in header}
    return [field for field in REQUIRED if not names.intersection(ALIASES[field])]


def has_columns(text: str) -> bool:
    try:
        return not missing_columns(text)
    except csv.Error:
        return False


def parse_csv(text: str, company: str = "", timeframe: str = "", errors: list | None = None) -> tuple[list, list]:
    errors = [] if errors is None else errors
    rows = []
    try:
        # A file in the wrong shape is refused whole, not read as a list with nothing in it.
        missing = missing_columns(text)
        if missing:
            errors.append({"where": "header", "message": f"missing column(s): {', '.join(missing)}"})
            return rows, errors
        for number, record in enumerate(csv.DictReader(io.StringIO(text.lstrip("\ufeff"))), start=2):
            if len(rows) >= MAX_ROWS:
                errors.append({"where": f"line {number}", "message": "too many rows"})
                break
            row = row_from(record, errors, f"line {number}", company, timeframe)
            if row:
                rows.append(row)
    except csv.Error as exc:
        errors.append({"where": "file", "message": f"not a readable CSV ({exc})"})
    return rows, errors


def parse_json(text: str, company: str = "", timeframe: str = "") -> tuple[list, list]:
    errors: list = []
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        return [], [{"where": "file", "message": "not valid JSON"}]
    records = data.get("rows") if isinstance(data, dict) else data
    if not isinstance(records, list):
        return [], [{"where": "file", "message": 'expected a list of rows, or {"rows": [...]}'}]
    rows = []
    for number, record in enumerate(records[:MAX_ROWS], start=1):
        if not isinstance(record, dict):
            errors.append({"where": f"row {number}", "message": "not an object"})
            continue
        row = row_from(record, errors, f"row {number}", company, timeframe)
        if row:
            rows.append(row)
    return rows, errors


def parse_directory(root: str, scopes: set | None = None) -> tuple[list, list]:
    """A checkout with one folder per company and one CSV per timeframe."""
    rows, errors = [], []
    for company in sorted(os.listdir(root)):
        folder = os.path.join(root, company)
        if company.startswith(".") or not os.path.isdir(folder) or os.path.islink(folder):
            continue
        for name in sorted(os.listdir(folder)):
            timeframe = TIMEFRAME_FILES.get(name.lower())
            path = os.path.join(folder, name)
            if not timeframe or os.path.islink(path) or os.path.getsize(path) > 5_000_000:
                continue
            with open(path, encoding="utf-8", errors="replace", newline="") as handle:
                text = handle.read()
            if scopes is not None and has_columns(text):
                scopes.add((company, timeframe))
            found, problems = parse_csv(text, company, timeframe)
            rows += found
            errors += [{"where": f"{company}/{name} {e['where']}", "message": e["message"]} for e in problems]
            if len(rows) > MAX_ROWS:
                return rows[:MAX_ROWS], errors + [{"where": root, "message": "too many rows"}]
    return rows, errors
