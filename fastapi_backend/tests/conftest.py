"""
Fixtures for the API tests. Nothing leaves the machine: the database is in memory
and calls to Groq, LeetCode or GitHub are answered here.
"""
import os

os.environ.update(
    SECRET_KEY="tests-only",
    GROQ_API_KEY="stub",
    FRONTEND_ORIGINS="http://localhost:5173",
    BACKEND_BASE_URL="http://testserver",
    ENCRYPTION_KEY="MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=",
)

import types

import bcrypt
import bson
import httpx
import pytest

mongomock = pytest.importorskip("mongomock")

if not hasattr(bcrypt, "__about__"):  # passlib 1.7 with bcrypt 4+
    bcrypt.__about__ = types.SimpleNamespace(__version__=bcrypt.__version__)
    _hashpw = bcrypt.hashpw
    bcrypt.hashpw = lambda password, salt: _hashpw(password[:72], salt)


class Cursor:
    def __init__(self, cursor):
        self.cursor = cursor

    def sort(self, *a, **k):
        self.cursor = self.cursor.sort(*a, **k)
        return self

    def skip(self, n):
        self.cursor = self.cursor.skip(n)
        return self

    def limit(self, n):
        self.cursor = self.cursor.limit(n)
        return self

    async def to_list(self, length=None):
        rows = list(self.cursor)
        return rows[:length] if length else rows

    def __aiter__(self):
        self.rows = iter(self.cursor)
        return self

    async def __anext__(self):
        try:
            return next(self.rows)
        except StopIteration:
            raise StopAsyncIteration


def storable(*args):
    """mongomock accepts values that MongoDB refuses (a plain date, for one). Refuse them too."""
    for a in args:
        if isinstance(a, (dict, list)):
            bson.encode({"v": a})


class Collection:
    def __init__(self, collection):
        self.collection = collection

    def find(self, *a, **k):
        storable(*a)
        return Cursor(self.collection.find(*a, **k))

    def aggregate(self, pipeline, **k):
        storable(pipeline)
        return Cursor(self.collection.aggregate(pipeline))

    def __getattr__(self, name):
        method = getattr(self.collection, name)

        async def call(*a, **k):
            if name in ("create_index", "create_indexes"):
                return "ok"
            storable(*a)
            return method(*a, **k)

        return call


class Database:
    def __init__(self, database):
        self.database = database

    def __getitem__(self, name):
        return Collection(self.database[name])

    def __getattr__(self, name):
        return Collection(self.database[name])

    async def command(self, *a, **k):
        return {"ok": 1}


class Client:
    def __init__(self):
        self.client = mongomock.MongoClient()

    def __getitem__(self, name):
        return Database(self.client[name])


import app.db as app_db  # noqa: E402

app_db._client = Client()

from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.main import app as application  # noqa: E402
from app.middleware import RateLimitMiddleware  # noqa: E402

PASSWORD = "correct horse"


@pytest.fixture
def raw():
    """The in-memory database, emptied, for arranging and checking data directly."""
    database = app_db._client.client[get_settings().mongodb_db]
    for name in database.list_collection_names():
        database[name].delete_many({})
    RateLimitMiddleware.ip_requests.clear()
    RateLimitMiddleware.account_requests.clear()
    return database


@pytest.fixture
def outside(monkeypatch):
    """Hosts the app tried to reach."""
    hosts = []

    async def send(self, request, **k):
        hosts.append(request.url.host)
        if request.url.host == "api.groq.com":
            body = {"choices": [{"message": {"content": "stub"}}], "usage": {"total_tokens": 100}}
            return httpx.Response(200, request=request, json=body)
        if request.url.host == "leetcode.com":
            return httpx.Response(200, request=request, json={"data": {"question": {"content": "<p>text</p>"}}})
        return httpx.Response(404, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    return hosts


@pytest.fixture
def visitor(raw, outside):
    """Makes browsers that are not logged in."""
    return lambda: TestClient(application, raise_server_exceptions=False)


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
def company(raw):
    """A company with 25 questions; many share a frequency, so ties matter."""
    company_id = raw.companies.insert_one({"name": "Acme (Labs)", "slug": "acme-labs"}).inserted_id
    raw.questions.insert_many(
        {
            "title": f"Question {i}", "titleSlug": f"question-{i}", "difficulty": "EASY",
            "link": f"https://leetcode.com/problems/question-{i}/", "topics": "Array, Hash Table",
            "frequency": (i * 7) % 5, "acceptance_rate": 0.5, "timeframe": "all_time",
            "company_id": company_id, "removed": False,
        }
        for i in range(25)
    )
    return company_id
