"""
Fixtures for the API tests. They use a real MongoDB (a throwaway database that is dropped
afterwards), so indexes, atomic updates and migrations behave as they do in production.
Nothing else leaves the machine: model providers, LeetCode and GitHub are answered here.

    MONGODB_TEST_URI=mongodb://127.0.0.1:27017 pytest
"""
import json
import os
from collections import deque
from urllib.parse import urlsplit

MONGODB_URI = os.environ.get("MONGODB_TEST_URI", "mongodb://127.0.0.1:27017")
# The tests delete everything in their database, so they only ever talk to this machine.
if urlsplit(MONGODB_URI).hostname not in ("127.0.0.1", "localhost", "::1"):
    raise RuntimeError("MONGODB_TEST_URI must point at a local MongoDB.")

os.environ.update(
    APP_ENV="test",
    MONGODB_URI=MONGODB_URI,
    MONGODB_DB_NAME=f"grindmate_test_{os.getpid()}",
    SECRET_KEY="tests-only-" + "x" * 32,
    GROQ_API_KEY="stub",
    FRONTEND_ORIGINS="http://localhost:5173",
    BACKEND_BASE_URL="http://testserver",
    ENCRYPTION_KEY="MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=",
)

import httpx  # noqa: E402
import httpx2  # noqa: E402
import pytest  # noqa: E402
from anyio.from_thread import start_blocking_portal  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pymongo import MongoClient  # noqa: E402

from app.catalog import migrate  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import get_database  # noqa: E402
from app.init_db import create_indexes  # noqa: E402
from app.main import app as application  # noqa: E402
from app.middleware import RateLimitMiddleware  # noqa: E402

PASSWORD = "correct horse"


@pytest.fixture(scope="session")
def portal():
    """One event loop for every test client, because the database driver belongs to one loop."""
    with start_blocking_portal() as running:
        yield running


@pytest.fixture(scope="session")
def mongo(portal):
    client = MongoClient(MONGODB_URI, tz_aware=True, serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    name = get_settings().mongodb_db
    assert name.startswith("grindmate_test_")
    client.drop_database(name)
    assert portal.call(lambda: create_indexes(get_database())) == []
    yield client[name]
    client.drop_database(name)
    client.close()


@pytest.fixture
def raw(mongo):
    """The test database, emptied, for arranging and checking data directly."""
    for name in mongo.list_collection_names():
        mongo[name].delete_many({})
    RateLimitMiddleware.hits.clear()
    return mongo


@pytest.fixture
def run(portal):
    """Run an async function on the same loop the app uses: run(fn, *args)."""
    return portal.call


class Outside(list):
    """Hosts the app tried to reach, what it sent, and what the model should say next."""

    def __init__(self):
        super().__init__()
        self.requests: list[dict] = []
        self.replies: deque = deque()  # a string, or (status, headers)


@pytest.fixture
def outside(monkeypatch):
    seen = Outside()

    async def send(client, request, **k):
        host = request.url.host
        if host == "testserver":
            raise AssertionError("test clients do not use this path")
        seen.append(host)
        body = json.loads(request.content) if request.content else None
        seen.requests.append({"host": host, "path": request.url.path, "body": body, "headers": dict(request.headers)})
        if host in ("api.groq.com", "api.openai.com"):
            reply = seen.replies.popleft() if seen.replies else "stub"
            if not isinstance(reply, str):
                return httpx.Response(reply[0], request=request, headers=reply[1], json=reply[2] if len(reply) > 2 else {"error": {"message": "secret detail"}})
            if host == "api.groq.com":
                data = {"choices": [{"message": {"content": reply}}], "usage": {"total_tokens": 100}}
            else:
                data = {"status": "completed", "usage": {"input_tokens": 80, "output_tokens": 20},
                        "output": [{"type": "message", "content": [{"type": "output_text", "text": reply}]}]}
            return httpx.Response(200, request=request, json=data)
        if host == "leetcode.com":
            question = {"content": "<p>Given an array of integers, return two indices that add to the target.</p>"
                                   "<p>Constraints: 2 &lt;= nums.length &lt;= 10000</p>"}
            return httpx.Response(200, request=request, json={"data": {"question": question}})
        return httpx.Response(404, request=request)

    async def refuse(client, request, **k):
        raise AssertionError(f"unexpected outbound request to {request.url.host}")

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    monkeypatch.setattr(httpx2.AsyncClient, "send", refuse)
    return seen


@pytest.fixture
def visitor(raw, outside, portal):
    """Makes browsers that are not logged in."""

    def make():
        browser = TestClient(application, raise_server_exceptions=False)
        browser.portal = portal
        return browser

    return make


@pytest.fixture
def person(visitor):
    """Makes browsers logged in to a new account. `.id` and `.email` say whose."""

    def make(email="ada@example.com"):
        browser = visitor()
        r = browser.post("/users.json", json={"email": email, "password": PASSWORD})
        assert r.status_code == 201, r.text
        browser.id, browser.email = r.json()["id"], email
        browser.headers["X-CSRF-Token"] = r.json()["csrf_token"]
        return browser

    return make


@pytest.fixture
def admin(person, raw):
    browser = person("admin@example.com")
    raw.users.update_one({"email": browser.email}, {"$set": {"role": "admin"}})
    return browser


@pytest.fixture
def company(raw, run):
    """A company with 25 questions, carried into the catalog the way existing data is."""
    company_id = raw.companies.insert_one({"name": "Acme (Labs)", "slug": "acme-labs"}).inserted_id
    raw.questions.insert_many(
        [{
            "title": f"Question {i}", "titleSlug": f"question-{i}", "difficulty": "EASY",
            "link": f"https://leetcode.com/problems/question-{i}/", "topics": "Array, Hash Table",
            "frequency": (i * 7) % 5, "acceptance_rate": 0.5, "timeframe": "all_time",
            "company_id": company_id, "removed": False,
        } for i in range(25)]
    )
    run(lambda: migrate.apply(get_database()))
    return company_id
