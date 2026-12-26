"""
Records what the web app is told, so the whole site can be looked at with no backend running.

    python -m scripts.preview_data [--uri mongodb://127.0.0.1:27017]

It drops and re-creates the database `grindmate_preview` on this machine, fills it with invented companies and one
invented learner, asks the real app (in this process, nothing listens) for every screen's data, and writes
frontend/preview/data.json. The model and the problem texts are written here; no request leaves this machine.
Run it again when an answer from the server changes shape.
"""
import argparse
import asyncio
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

import httpx

from scripts import demo_server as demo

DB = "grindmate_preview"
OUT = Path(__file__).resolve().parents[2] / "frontend" / "preview" / "data.json"
EMAIL, PASSWORD = "sample@example.com", "sample-learner-9"

# title, difficulty, topics, statement
PROBLEMS = [
    ("Pair With Target Sum", "EASY", "Array, Hash Table",
     "Given a list of whole numbers and a target, return the positions of two numbers that add up to the target."),
    ("Longest Calm Window", "MEDIUM", "String, Sliding Window",
     "Given a string, return the length of the longest stretch in which no letter appears twice."),
    ("Merge Sorted Shifts", "EASY", "Array, Two Pointers",
     "Two rosters are each sorted by start time. Return one roster, still sorted, holding every shift."),
    ("Island Count On A Grid", "MEDIUM", "Graph, Depth-First Search",
     "A grid holds land and water. Count the groups of land cells that touch side by side."),
    ("Balanced Brackets", "EASY", "String, Stack",
     "Decide whether every bracket in a string is closed by the same kind, in the right order."),
    ("Coin Change Table", "MEDIUM", "Dynamic Programming, Array",
     "Given coin values and an amount, return the fewest coins that make the amount, or -1."),
    ("Meeting Rooms Needed", "MEDIUM", "Array, Heap, Sorting",
     "Given start and end times, return the smallest number of rooms that fits every meeting."),
    ("Shortest Route Through Locks", "HARD", "Graph, Breadth-First Search",
     "A maze has doors and keys. Return the fewest steps that reach the exit, or -1."),
    ("Kth Largest Reading", "MEDIUM", "Heap, Array", "Return the k-th largest value in a list of sensor readings."),
    ("Rotate The Log", "EASY", "Array", "Move every entry of a list k places to the right, in place."),
    ("Word Ladder Lengths", "HARD", "Graph, String",
     "Change one letter at a time, always landing on a known word. Return the shortest chain."),
    ("Stock Cooldown", "MEDIUM", "Dynamic Programming",
     "Buy and sell over a price list with one day of rest after each sale. Return the best profit."),
]
COMPANIES = {"Acme Labs": range(12), "Globex": range(0, 12, 2), "Initech": (1, 3, 5, 6, 7),
             "Northwind": (0, 4, 8, 9), "Kestrel Systems": (2, 3, 7, 10, 11), "Bluefin": (0, 1, 5)}

HINTS = {
    1: "Say the question back in one sentence. Which part of the input decides the answer, and what would make two inputs give different answers?",
    2: "You are repeatedly asking whether you have met a value before. What structure answers that question quickly?",
    3: "Walk the input once. Keep what you have already seen, with where you saw it, and check before you add.",
    4: "For each item: work out what would complete it. If that is in your record, you are done. Otherwise store this item and move on.",
    5: "Skeleton:\n\n    seen = {}\n    for position, value in enumerate(items):\n        # 1. what would complete this value?\n        # 2. is it in seen?\n        # 3. remember this value",
    6: "A full solution, shown because you asked for it:\n\n    def solve(nums, target):\n        seen = {}\n        for i, n in enumerate(nums):\n            if target - n in seen:\n                return [seen[target - n], i]\n            seen[n] = i",
}
REPLY = {"text": "What does the statement ask you to return, and what do the limits on the input rule out?"}
FIELDS: dict[str, str] = {}


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def csv_for(company, pick, timeframe):
    lines = ["company,timeframe,difficulty,title,frequency,acceptance rate,link,topics"]
    for i, n in enumerate(pick):
        title, difficulty, topics, _ = PROBLEMS[n]
        lines.append(f'{company},{timeframe},{difficulty},{title},{max(20, 100 - i * 7)},0.5,'
                     f'https://leetcode.com/problems/{slug(title)}/,"{topics}"')
    return "\n".join(lines)


async def seed(db):
    from app.catalog import imports, parse
    from app.init_db import create_indexes

    await db.client.drop_database(DB)
    await create_indexes(db)
    today = date.today()
    for when, held_back in ((today - timedelta(days=75), 1), (today - timedelta(days=12), 0)):
        rows = []
        for company, pick in COMPANIES.items():
            pick = list(pick)[:len(pick) - held_back]
            for timeframe, part in (("30_days", pick[:max(3, len(pick) * 2 // 3)] + pick[-1:]), ("60_days", pick),
                                    ("90_days", pick), ("all_time", pick)):
                found, errors = parse.parse_csv(csv_for(company, dict.fromkeys(part), timeframe))
                assert not errors, errors
                rows += found
        snapshot = await imports.stage(db, rows, [], {"source_id": "demo", "source_name": "Invented sample data",
                                                      "license": "Made up for the preview", "snapshot_date": when.isoformat(),
                                                      "complete": True}, "demo")
        await imports.activate(db, snapshot["_id"], "demo")


def value(schema, defs, name=""):
    """Sample values for a structured reply, with the words chosen by `FIELDS`."""
    if "$ref" in schema:
        return value(defs[schema["$ref"].split("/")[-1]], defs, name)
    if "anyOf" in schema:
        return value(schema["anyOf"][0], defs, name)
    kind = schema.get("type")
    if kind == "object":
        return {k: value(v, defs, k) for k, v in schema.get("properties", {}).items()}
    if kind == "array":
        return [value(schema.get("items", {"type": "string"}), defs, name) for _ in range(max(1, schema.get("minItems", 0)))]
    if kind == "string" and "enum" not in schema and not schema.get("pattern"):
        return FIELDS.get(name) or f"A sample {name.replace('_', ' ')}."
    return demo.sample(schema, defs, name)


async def outside(client, request, **_):
    host = request.url.host
    if host == "api.groq.com":
        body = json.loads(request.content)
        if body.get("response_format"):
            system = body["messages"][0]["content"]
            schema = json.loads(system[system.index("matching this JSON schema:") + 26:].strip())
            answer = value(schema, schema.get("$defs", {}))
            ids = re.findall(r"([0-9a-f]{24}) interview_", body["messages"][-1]["content"])
            for point in answer.get("points", []) if ids else []:
                point["event_ids"] = ids[:1]
            text = json.dumps(answer)
        else:
            text = REPLY["text"]
        return httpx.Response(200, request=request, json={"choices": [{"message": {"content": text}}],
                                                          "usage": {"prompt_tokens": 80, "completion_tokens": 20}})
    if host == "leetcode.com":
        wanted = json.loads(request.content)["variables"]["slug"]
        title, _, _, text = next(p for p in PROBLEMS if slug(p[0]) == wanted)
        content = f"<p>{text}</p><p><strong>Example</strong></p><pre>Input: a small case\nOutput: its answer</pre>" \
                  "<p><strong>Constraints</strong></p><ul><li>1 &lt;= size of the input &lt;= 10000</li></ul>"
        code = [{"lang": "Python3", "langSlug": "python3", "code": "class Solution:\n    def solve(self, items):\n        "},
                {"lang": "JavaScript", "langSlug": "javascript", "code": "function solve(items) {\n  \n}"}]
        return httpx.Response(200, request=request, json={"data": {"question": {"content": content, "codeSnippets": code}}})
    raise AssertionError(f"blocked outbound request to {host}")


class App:
    """The real application, called in this process, with cookies and the CSRF token kept like a browser does."""

    def __init__(self, client):
        self.client, self.csrf, self.got = client, "", {}

    async def call(self, method, path, body=None, query=None, *, ok=(200, 201, 204)):
        headers = {"Origin": "http://localhost:4600", **({"X-CSRF-Token": self.csrf} if method != "GET" and self.csrf else {})}
        r = await self.client.request(method, path, json=body, params=query, headers=headers)
        if r.status_code not in ok:
            raise SystemExit(f"{method} {path} answered {r.status_code}: {r.text[:300]}")
        data = r.json() if r.content and "json" in r.headers.get("content-type", "") else None
        if isinstance(data, dict) and data.get("csrf_token"):
            self.csrf = data["csrf_token"]
        return data

    async def get(self, path, query=None, *, also=()):
        """Ask, and keep the answer under its address (and any other address that means the same)."""
        data = await self.call("GET", path, query=query, ok=(200, 404))
        if data is None:
            return None
        tail = f"?{urlencode(sorted(query.items()))}" if query else ""
        for name in (path, *also):
            self.got[f"GET {name}{tail}"] = data
        return data

    async def post(self, path, body=None, *, keep=None, method="POST", ok=(200, 201, 204)):
        data = await self.call(method, path, body if body is not None else {}, ok=ok)
        if keep:
            self.got[keep] = data
        return data


async def backdate(db, days_ago, collection, match, fields):
    moment = datetime.now(timezone.utc) - timedelta(days=days_ago)
    await db[collection].update_many(match, {"$set": {name: moment for name in fields}})


async def record(app: App, db):
    from bson import ObjectId

    today = date.today()
    await app.post("/users.json", {"email": EMAIL, "password": PASSWORD, "timezone": "UTC",
                                   "security_question_id": 1, "security_answer": "Sampleville"}, keep="POST /users.json")
    await db["users"].update_one({"email": EMAIL}, {"$set": {"role": "admin"}})
    await app.post("/auth/refresh")

    companies = await app.get("/companies")
    problems = {q["title"]: q for q in await app.call("GET", "/companies/acme-labs/questions.json", query={"timeframe": "all_time"})}
    qid = {title: q["id"] for title, q in problems.items()}

    # ---- a learner's history: finished questions, a half-written one, help, tutor talk ----
    history = [  # title, days ago, help levels opened, outcome, minutes
        ("Pair With Target Sum", 9, 0, "solved", 14), ("Balanced Brackets", 8, 1, "solved", 11),
        ("Merge Sorted Shifts", 6, 3, "solved", 26), ("Longest Calm Window", 5, 4, "stuck", 35),
        ("Island Count On A Grid", 4, 2, "stuck", 31), ("Rotate The Log", 2, 0, "solved", 9),
        ("Coin Change Table", 1, 5, "solved", 44),
    ]
    for title, ago, levels, outcome, minutes in history:
        ref = qid[title]
        await app.call("GET", f"/questions/{ref}/leetcode-content")
        await app.post(f"/questions/{ref}/workspace", {"base_version": 0, "language": "python3",
                       "code": "class Solution:\n    def solve(self, items):\n        seen = {}\n        return seen\n",
                       "notes": "Keep what has been seen; check before adding.",
                       "approach_initial": "Compare every pair.", "approach_final": "One pass with a record of what was seen."},
                       method="PUT")
        for level in range(1, levels + 1):
            REPLY["text"] = HINTS[level]
            await app.post(f"/questions/{ref}/hints/{level}/unlock", {"override": False}, keep=f"POST /hints/{level}")
        if levels == 5:  # the sixth has its own wording to record; the attempt still counts as level five or above
            REPLY["text"] = HINTS[6]
            await app.post(f"/questions/{ref}/hints/6/unlock", {"override": False}, keep="POST /hints/6")
        await app.post(f"/questions/{ref}/attempts/finish", {"outcome": outcome, "seconds": minutes * 60})
        if outcome == "solved":
            await app.post(f"/questions/{ref}/solve.json", {"time_spent_seconds": minutes * 60})
        key = {"question_id": ObjectId(ref)}
        await backdate(db, ago, "attempts", key, ["created_at", "started_at", "finished_at", "updated_at"])
        await backdate(db, ago, "user_questions", key, ["solved_at"])
        await backdate(db, ago, "session_events", key, ["created_at", "at"])

    REPLY["text"] = ("Start from the limits: up to ten thousand items. What does that say about comparing every pair, "
                     "and what would you need to remember to avoid it?")
    await app.post("/tutor/chat", {"question_id": qid["Meeting Rooms Needed"], "message": "What should I look at first?",
                                   "tutor_mode": "socratic"}, keep="POST /tutor/chat")
    await app.post(f"/questions/{qid['Meeting Rooms Needed']}/workspace",
                   {"base_version": 0, "language": "python3", "notes": "Sort by start time. Then what frees a room?",
                    "code": "class Solution:\n    def solve(self, meetings):\n        meetings.sort()\n        rooms = []\n"},
                   method="PUT")

    # ---- what comes back for review: two due today, the rest later ----
    for title, days in (("Longest Calm Window", 0), ("Island Count On A Grid", 1)):
        await db["review_items"].update_one({"question_id": ObjectId(qid[title])},
                                            {"$set": {"due_on": (today - timedelta(days=days)).isoformat()}})

    # ---- the mistake notebook and flashcards ----
    mistakes = [
        ("Forgot the empty input", "edge_case", "Returned the first item without checking that there was one.",
         "Handle the empty list before the loop.", "Longest Calm Window"),
        ("Window moved back to an older position", "off_by_one", "A repeated letter pulled the left edge backwards.",
         "Take the larger of the current edge and the one after the repeat.", "Longest Calm Window"),
        ("Marked a cell too late", "implementation", "Cells were marked when popped, so they were queued twice.",
         "Mark a cell the moment it goes on the stack.", "Island Count On A Grid"),
        ("Assumed coins could be used once", "understanding", "The table was filled from the top down.",
         "Read the statement for how often each value may be used.", "Coin Change Table"),
    ]
    made = []
    for title, category, what, instead, on in mistakes:
        made.append(await app.post("/memory/mistakes", {"title": title, "category": category, "description": what,
                                                         "correction": instead, "question_id": qid[on]}))
    ids = [ObjectId(m["id"]) for m in made]
    await db["mistakes"].update_one({"_id": ids[1]}, {"$set": {"status": "suggested", "source": "ai"}})
    await db["mistakes"].update_one({"_id": ids[2]}, {"$set": {"review_status": "reviewing"}})
    await db["mistakes"].update_one({"_id": ids[3]}, {"$set": {"review_status": "resolved"}})

    cards = [
        ("When is a hash map better than sorting first?", "When the original positions have to survive, or one pass is enough."),
        ("What moves the left edge of a sliding window?", "A repeat inside the window. The edge only ever moves forward."),
        ("Why mark a grid cell when it is pushed, not when it is popped?", "So the same cell is never queued twice."),
        ("What does a min-heap of end times tell you in a room problem?", "The room that frees first. If it frees after the next start, you need another."),
        ("How do you fill a coin table when coins can repeat?", "Go through amounts upwards, so a coin can build on itself."),
    ]
    for n, (front, back) in enumerate(cards):
        card = await app.post("/memory/flashcards", {"front": front, "back": back})
        if n >= 3:
            await db["flashcards"].update_one({"_id": ObjectId(card["id"])},
                                              {"$set": {"due_on": (today + timedelta(days=2 + n)).isoformat(), "stage": 1}})

    # ---- everything else a screen can open ----
    FIELDS.update(statement="Return the positions of two readings that add up to the target, without comparing every pair.",
                  reasoning="The answer depends on values already passed, which suggests remembering them.",
                  feedback="The idea holds. Say why each item only needs to be looked at once.",
                  summary="You named the pattern early and tested one edge case before finishing.",
                  title="Sample suggestion", description="Seen in your notes.", correction="Check it before the loop.",
                  question="What happens to your approach if the input arrives one value at a time?",
                  change="The input now arrives one value at a time.", observation="You explained the cost before coding.")
    REPLY["text"] = "Good. What is the cost of your plan, in time and in memory?"
    pair = qid["Pair With Target Sum"]
    pattern = await app.post("/practice/pattern-challenges", {}, keep="POST /practice/pattern-challenges")
    await app.post(f"/practice/pattern-challenges/{pattern['id']}/answer", {"guess": "Hash Table", "reasoning": "We look values up."},
                   keep="POST /practice/pattern-challenges/answer")
    constraint = await app.post(f"/questions/{pair}/challenges/constraint", keep="POST /challenges/constraint")
    await app.post(f"/practice/constraints/{constraint['id']}/answer", {"answer": "Keep a map that grows as values arrive."},
                   keep="POST /practice/constraints/answer")
    for case in ({"input": "[], 5", "expected_output": "no pair", "reason": "Nothing to look at."},
                 {"input": "[3, 3], 6", "expected_output": "[0, 1]", "reason": "The same value twice."}):
        await app.post(f"/questions/{pair}/edge-cases", case, keep="POST /edge-cases")
    await app.post(f"/questions/{pair}/edge-cases/suggest", keep="POST /edge-cases/suggest")
    await app.post(f"/questions/{pair}/explanations",
                   {"main_idea": "Remember each value with its position and look for the complement.",
                    "complexity": "One pass, linear memory.", "feedback": True}, keep="POST /explanations")
    await app.post(f"/questions/{pair}/snapshots", {"code": "for a in nums:\n    for b in nums:\n        ...",
                   "language": "python3", "label": "First idea", "time_complexity": "O(n^2)"})
    await app.post(f"/questions/{pair}/snapshots", {"code": "seen = {}\nfor i, n in enumerate(nums):\n    ...",
                   "language": "python3", "label": "One pass", "time_complexity": "O(n)", "external_result": "accepted"})

    await app.post("/prep/queue", {"companies": ["acme-labs"], "minutes_per_day": 45, "days": 14}, keep="POST /prep/queue",
                   ok=(200, 201, 422))

    finished = await app.post("/interviews", {"question_id": qid["Merge Sorted Shifts"], "minutes": 35})
    iid = finished["id"]
    await app.post(f"/interviews/{iid}/messages", {"text": "Both rosters are sorted, so I can walk them together.",
                                                   "ask_interviewer": True})
    await app.post(f"/interviews/{iid}/finish", {"external_result": "accepted", "code": "i = j = 0", "language": "python3"})
    await app.post(f"/interviews/{iid}/retrospective", keep="POST /interviews/retrospective")
    active = await app.post("/interviews", {"question_id": qid["Stock Cooldown"], "minutes": 35}, keep="POST /interviews")
    await app.post(f"/interviews/{active['id']}/messages", {"text": "I want to restate the problem first.",
                   "ask_interviewer": True}, keep="POST /interviews/messages")

    # ---- every screen's questions ----
    await app.get("/users/current.json")
    await app.get("/auth/security-questions")
    await app.post("/auth/forget-password/initiate.json", {"email": EMAIL}, keep="POST /auth/forget-password/initiate.json")
    await app.get("/catalog/status")
    await app.get("/users/me/analytics")
    await app.get("/users/me/streak")
    await app.get("/analytics/user/recent-solved-companies", {"limit": 5})
    await app.get("/users/me/llm")
    await app.get("/review")
    await app.get("/memory/observations")
    await app.get("/memory/mistakes")
    await app.get("/memory/flashcards")
    await app.get("/tutor/sessions", {"limit": 20})
    await app.get("/prep/queue")
    await app.get("/learning/map")
    paths = await app.get("/learning/paths")
    for node in re.findall(r'"id": "([a-z0-9_-]+)"', json.dumps([app.got.get("GET /learning/map"), paths])):
        await app.get(f"/learning/nodes/{node}/problems")
    for days in (7, 30, 90):
        await app.get("/reports/preparation", {"days": days})

    for company in companies:
        refs = [company["id"], company.get("slug") or company["id"]]
        await app.get(f"/companies/{refs[0]}", also=[f"/companies/{refs[1]}"])
        await app.get(f"/companies/{refs[0]}/topics", also=[f"/companies/{refs[1]}/topics"])
        for timeframe in ("30_days", "60_days", "90_days", "more_than_six_months", "all_time"):
            await app.get(f"/companies/{refs[0]}/questions.json", {"timeframe": timeframe},
                          also=[f"/companies/{refs[1]}/questions.json"])
        await app.get(f"/companies/{refs[0]}/questions", {"limit": 10, "sort": "priority", "timeframe": "all_time"},
                      also=[f"/companies/{refs[1]}/questions"])
        await app.get(f"/companies/{refs[0]}/questions.json", {"limit": 1, "sort": "recency"},
                      also=[f"/companies/{refs[1]}/questions.json"])
    await app.get("/prep/companies", {"companies": "acme-labs,globex", "timeframe": "all_time"})
    await app.get("/questions/random/smart", {"include_solved": "false"})
    await app.get("/companies/acme-labs/questions/random.json", {"timeframe": "all_time"})

    for q in problems.values():
        ref, other = q["id"], q.get("titleSlug") or slug(q["title"])
        await app.call("GET", f"/questions/{ref}/leetcode-content")  # fetched once, then kept by the server
        for tail in ("", "/leetcode-content", "/hints", "/workspace", "/snapshots", "/timeline", "/explanations", "/edge-cases"):
            await app.get(f"/questions/{ref}{tail}", also=[f"/questions/{other}{tail}"])
        await app.get(f"/timer/{ref}/state")

    listed = await app.get("/interviews")
    rows = listed if isinstance(listed, list) else next((v for v in listed.values() if isinstance(v, list)), [])
    for row in rows:
        await app.get(f"/interviews/{row['id']}")
        await app.get(f"/interviews/{row['id']}/replay")

    # ---- admin screens ----
    await app.get("/analytics/admin/dashboard")
    await app.get("/api/admin/catalog/status")
    await app.get("/api/admin/catalog/sources")
    imported = await app.get("/api/admin/catalog/imports")
    rows = imported if isinstance(imported, list) else next((v for v in imported.values() if isinstance(v, list)), [])
    for row in rows:
        await app.get(f"/api/admin/catalog/imports/{row['id']}")
    if len(rows) > 1:
        await app.get(f"/api/admin/catalog/imports/{rows[1]['id']}/compare/{rows[0]['id']}")
    await app.get("/api/admin/feedback")
    await app.get("/api/admin/evals/benchmark")
    await app.get("/api/admin/questions")
    await app.get("/api/admin/audit-logs")


async def run():
    from app.db import get_database
    from app.main import app as application
    from app.middleware.rate_limit_middleware import RateLimitMiddleware

    RateLimitMiddleware.MAX_REQUESTS, RateLimitMiddleware.AUTH_MAX_REQUESTS = 100_000, 1000
    db = get_database()
    await seed(db)
    real_send = httpx.AsyncClient.send
    httpx.AsyncClient.send = outside  # the app's own outbound calls are answered above
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=application), base_url="http://localhost:8000") as client:
        client.send = real_send.__get__(client)
        app = App(client)
        await record(app, db)
    text = json.dumps({"recorded": date.today().isoformat(), "answers": app.got}, indent=1, sort_keys=True)
    text = re.sub(r'"csrf_token": "[^"]*"', '"csrf_token": "preview"', text)
    for word in ("password_digest", "encrypted_password", "security_answer_digest", "hashed_password", "$2b$", PASSWORD):
        if word in text:
            raise SystemExit(f"Refusing to write: the recording holds '{word}'.")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(text + "\n")
    print(f"Wrote {len(app.got)} answers to {OUT} ({len(text) // 1024} KB)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--uri", default="mongodb://127.0.0.1:27027")
    args = ap.parse_args(argv)
    demo.DB = DB
    demo.configure(argparse.Namespace(uri=args.uri, web="http://localhost:4600", port=8000))
    asyncio.run(run())


if __name__ == "__main__":
    main()
