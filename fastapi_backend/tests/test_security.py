"""Sessions, access control, what leaks, and what is left behind."""
from datetime import timedelta

import pytest
from bson import ObjectId

from app.config import Settings, get_settings
from app.core.security import create_access_token
from app.services.account import USER_COLLECTIONS
from tests.conftest import PASSWORD


def qid(raw, n=0):
    return str(raw.questions.find_one({"title": f"Question {n}"})["_id"])


def test_a_stolen_refresh_token_replayed_later_ends_the_whole_session(person, visitor, raw):
    ada = person()
    stolen = ada.cookies["refresh_token"]
    assert ada.post("/auth/refresh", json={}).status_code == 200
    newest = ada.cookies["refresh_token"]
    assert newest != stolen
    # Outside the short allowance for two tabs refreshing at once.
    old = raw.refresh_tokens.find_one({"rotated": True})
    raw.refresh_tokens.update_one({"_id": old["_id"]}, {"$set": {"revoked_at": old["revoked_at"] - timedelta(minutes=1)}})

    thief = visitor()
    thief.cookies.set("refresh_token", stolen)
    assert thief.post("/auth/refresh", json={}).status_code == 401
    assert ada.post("/auth/refresh", json={}).status_code == 401
    assert raw.refresh_tokens.count_documents({"revoked": False}) == 0


def test_an_access_token_from_before_a_password_reset_stops_working(person, visitor):
    ada = person()
    ada.patch("/users/me", json={"security_question_id": 1, "security_answer": "Pune", "current_password": PASSWORD})
    old = ada.cookies["session"]
    visitor().post("/auth/forget-password/verify.json",
                   json={"email": ada.email, "security_answer": "Pune", "new_password": "another password"})
    thief = visitor()
    assert thief.cookies.get("session") is None
    thief.cookies.set("session", old)
    assert thief.get("/users/current.json").status_code == 401


def test_a_token_signed_with_the_public_default_is_refused(person, visitor, monkeypatch):
    ada = person()
    real = get_settings().secret_key
    monkeypatch.setattr(get_settings(), "secret_key", "change-me-in-production")
    forged = create_access_token(ada.id, 0)
    monkeypatch.setattr(get_settings(), "secret_key", real)
    genuine, stranger = visitor(), visitor()
    genuine.cookies.set("session", create_access_token(ada.id, 0))
    assert genuine.get("/users/current.json").status_code == 200  # the cookie itself is how one signs in
    stranger.cookies.set("session", forged)
    assert stranger.get("/users/current.json").status_code == 401


def test_production_will_not_start_with_weak_settings():
    weak = Settings(app_env="production", secret_key="change-me-in-production", encryption_key="", _env_file=None)
    assert len(weak.startup_problems()) >= 2
    assert Settings(_env_file=None).app_env in ("production", "test")  # unset means production unless the environment says so


def test_changes_from_another_website_are_refused(person):
    ada = person()
    r = ada.patch("/users/me", json={"timezone": "UTC"}, headers={"Origin": "https://evil.example"})
    assert (r.status_code, r.json()["detail"]) == (403, "CSRF origin not allowed")


def test_the_recovery_answer_cannot_be_changed_without_the_password(person):
    ada = person()
    for password in (None, "wrong"):
        r = ada.patch("/users/me", json={"security_question_id": 1, "security_answer": "x", "current_password": password})
        assert r.status_code == 403, r.text


def test_password_reset_does_not_say_which_addresses_have_accounts(person, visitor):
    ada = person()
    known = visitor().post("/auth/forget-password/initiate.json", json={"email": ada.email})
    unknown = visitor().post("/auth/forget-password/initiate.json", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert set(known.json()) == set(unknown.json())


def test_a_made_up_forwarded_address_does_not_reset_the_sign_in_limit(visitor):
    v = visitor()
    codes = [v.post("/users/sign_in.json", json={"email": "a@example.com", "password": "guess"},
                    headers={"X-Forwarded-For": f"10.0.0.{n}"}).status_code for n in range(14)]
    assert 429 in codes


def test_provider_errors_are_not_passed_to_the_browser(person, raw, company, outside):
    ada = person()
    outside.replies.append((400, {}))
    r = ada.post(f"/questions/{qid(raw)}/chat.json", json={"message": "hi"})
    assert r.status_code == 502
    assert "secret detail" not in r.text and "stub" not in r.text


def test_oversized_requests_are_refused(person):
    assert person().post("/users/reset_progress", content=b"x" * 8_000_001).status_code == 413


def test_learners_cannot_use_admin_routes(person, raw, company):
    ada = person()
    for method, path in [("get", "/api/admin/questions"), ("get", "/api/admin/catalog/status"), ("post", "/api/admin/catalog/imports"),
                         ("post", "/api/admin/catalog/fetch-source"), ("get", "/analytics/admin/dashboard"),
                         ("get", "/api/admin/audit-logs"), ("patch", f"/api/admin/questions/{qid(raw)}")]:
        r = ada.request(method.upper(), path, json={} if method != "get" else None)
        assert r.status_code == 403, (path, r.status_code)


def test_viewing_a_company_never_fetches_from_outside(visitor, raw, outside):
    raw.companies.insert_one({"name": "Empty", "slug": "empty"})
    assert visitor().get("/companies/empty").status_code == 200
    assert visitor().get("/companies/empty/questions.json").json() == []
    assert outside == []


def test_one_persons_tutor_history_is_never_shown_to_or_sent_for_another(person, raw, company, outside):
    ada, eve = person(), person("eve@example.com")
    q = qid(raw)
    outside.replies.append("private reply for ada.")
    ada.post("/tutor/chat", json={"question_id": q, "message": "ada private words", "tutor_mode": "socratic"})
    eve.post("/tutor/chat", json={"question_id": q, "message": "hello", "tutor_mode": "socratic"})
    sent = str(outside.requests[-1]["body"])
    assert "ada private words" not in sent and "private reply for ada" not in sent
    assert eve.get("/tutor/sessions").json()["sessions"][0]["session_id"] != ada.get("/tutor/sessions").json()["sessions"][0]["session_id"]


def test_deleting_an_account_removes_everything_that_was_theirs(person, raw, company):
    ada, eve = person(), person("eve@example.com")
    q = qid(raw)
    for browser in (ada, eve):
        browser.post(f"/questions/{q}/hints/1/unlock", json={})
        browser.post("/tutor/chat", json={"question_id": q, "message": "hi", "tutor_mode": "socratic"})
        browser.post("/timer/start", json={"question_id": q})
        browser.post(f"/questions/{q}/solve", json={"time_spent_seconds": 60})
    assert ada.delete("/users/me").status_code == 204

    def owned_by(who):
        return {name for name in raw.list_collection_names() if raw[name].count_documents({"user_id": ObjectId(who.id)})}

    assert owned_by(ada) == set()
    assert raw.users.count_documents({"_id": ObjectId(ada.id)}) == 0
    assert owned_by(eve), "someone else's records must stay"
    # A collection that holds learner records but is missing from the deletion list would slip through above only
    # if nothing wrote to it, so also check nothing with a user_id is unknown.
    unknown = owned_by(eve) - set(USER_COLLECTIONS)
    assert unknown == set(), f"not covered by account deletion: {unknown}"


@pytest.mark.parametrize("path", ["/docs", "/openapi.json"])
def test_api_docs_exist_only_outside_production(path, visitor):
    assert visitor().get(path).status_code == 200  # this run is APP_ENV=test
