"""
The real app on a throwaway local database, with invented companies and a stand-in for the model.
For the end-to-end tests and for trying the screens. No request leaves this machine.

    python -m scripts.demo_server [--port 8000] [--web http://localhost:5173]

It drops and re-creates the database `grindmate_demo`. It adds one route that exists nowhere else,
GET /demo/admin?email=…, so a test can make its own account an administrator.
"""
import argparse
import asyncio
import base64
import json
import os
import re
import secrets
from urllib.parse import urlparse

DB = "grindmate_demo"
STATEMENT = ("<p>Given a list of whole numbers and a target, return the positions of two numbers that add up to the "
             "target. Each input has exactly one answer.</p><p>Constraints: 2 &lt;= nums.length &lt;= 10000</p>")
TITLES = [("Pair With Target Sum", "EASY", "Array, Hash Table"), ("Longest Calm Window", "MEDIUM", "String, Sliding Window"),
          ("Merge Sorted Shifts", "EASY", "Array, Two Pointers"), ("Island Count On A Grid", "MEDIUM", "Graph, Depth-First Search"),
          ("Balanced Brackets", "EASY", "String, Stack"), ("Coin Change Table", "MEDIUM", "Dynamic Programming, Array")]


def configure(args) -> None:
    if urlparse(args.uri).hostname not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit("Refusing: the demo drops its database, so it only runs against MongoDB on this machine.")
    os.environ.update(
        APP_ENV="development", MONGODB_URI=f"{args.uri.rstrip('/')}/{DB}", MONGODB_DB_NAME=DB,
        SECRET_KEY=secrets.token_hex(32), ENCRYPTION_KEY=base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
        GROQ_API_KEY="stand-in", FRONTEND_ORIGINS=args.web, BACKEND_BASE_URL=f"http://localhost:{args.port}",
        FREE_REQUESTS_PER_DAY="200", GLOBAL_FREE_REQUESTS_PER_DAY="500", DATASET_SOURCES="")


def sample(schema, defs, name=""):
    """The smallest value that satisfies a JSON schema."""
    if "$ref" in schema:
        return sample(defs[schema["$ref"].split("/")[-1]], defs, name)
    if "anyOf" in schema:
        return sample(schema["anyOf"][0], defs, name)
    if "enum" in schema:
        return schema["enum"][0]
    kind = schema.get("type")
    if kind == "string" and schema.get("pattern", "").startswith("^("):
        return schema["pattern"][2:].split("|")[0].rstrip(")$")
    if kind == "object":
        return {k: sample(v, defs, k) for k, v in schema.get("properties", {}).items()}
    if kind == "array":
        return [sample(schema.get("items", {"type": "string"}), defs, name) for _ in range(max(1, schema.get("minItems", 0)))]
    if kind in ("integer", "number"):
        return schema.get("minimum", 1)
    if kind == "boolean":
        return False
    return f"[stand-in] {name.replace('_', ' ') or 'text'}"


def stand_in() -> None:
    """Answer the model and the statement lookup here; refuse every other outbound request."""
    import httpx

    async def send(client, request, **_):
        host = request.url.host
        if host == "api.groq.com":
            body = json.loads(request.content)
            if body.get("response_format"):
                system = body["messages"][0]["content"]
                schema = json.loads(system[system.index("matching this JSON schema:") + 26:].strip())
                value = sample(schema, schema.get("$defs", {}))
                ids = re.findall(r"([0-9a-f]{24}) interview_", body["messages"][-1]["content"])
                for point in value.get("points", []) if ids else []:
                    point["event_ids"] = ids[:1]
                text = json.dumps(value)
            else:
                text = ("[Stand-in, not a model] What does the statement ask you to return for this pair problem, "
                        "and what do the constraints on nums rule out?")
            return httpx.Response(200, request=request, json={"choices": [{"message": {"content": text}}],
                                                              "usage": {"prompt_tokens": 80, "completion_tokens": 20}})
        if host == "leetcode.com":
            return httpx.Response(200, request=request, json={"data": {"question": {"content": STATEMENT}}})
        raise AssertionError(f"blocked outbound request to {host}")

    httpx.AsyncClient.send = send
    try:  # the provider SDKs may carry their own copy of the client
        import httpx2

        async def refuse(client, request, **_):
            raise AssertionError(f"blocked outbound request to {request.url.host}")

        httpx2.AsyncClient.send = refuse
    except ImportError:
        pass


def csv_for(company, pick, timeframe):
    lines = ["company,timeframe,difficulty,title,frequency,acceptance rate,link,topics"]
    for n in pick:
        title, difficulty, topics = TITLES[n]
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        lines.append(f'{company},{timeframe},{difficulty},{title},{100 - n * 6},0.5,https://leetcode.com/problems/{slug}/,"{topics}"')
    return "\n".join(lines)


async def seed(db) -> None:
    from app.catalog import imports, parse
    from app.init_db import create_indexes

    await db.client.drop_database(DB)
    await create_indexes(db)
    for date, size in (("2026-10-20", 5), ("2026-12-20", 6)):
        rows = []
        for company, pick in (("Acme Labs", range(size)), ("Globex", range(0, size, 2))):
            for timeframe in ("30_days", "all_time"):
                found, errors = parse.parse_csv(csv_for(company, pick, timeframe))
                assert not errors, errors
                rows += found
        snapshot = await imports.stage(db, rows, [], {"source_id": "demo", "source_name": "Invented demo data",
                                                      "license": "Made up for testing", "snapshot_date": date, "complete": True}, "demo")
        await imports.activate(db, snapshot["_id"], "demo")


async def serve(port: int) -> None:
    import uvicorn

    from app.db import get_database
    from app.main import app
    from app.middleware.rate_limit_middleware import RateLimitMiddleware

    RateLimitMiddleware.MAX_REQUESTS, RateLimitMiddleware.AUTH_MAX_REQUESTS = 5000, 100  # one machine runs every test
    db = get_database()
    await seed(db)

    @app.get("/demo/admin")
    async def make_admin(email: str):
        result = await db["users"].update_one({"email": email}, {"$set": {"role": "admin"}})
        return {"matched": result.matched_count}

    await uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")).serve()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--web", default="http://localhost:5173", help="the web app's address, for CORS")
    ap.add_argument("--uri", default="mongodb://127.0.0.1:27027")
    args = ap.parse_args(argv)
    configure(args)
    stand_in()
    asyncio.run(serve(args.port))


if __name__ == "__main__":
    main()
