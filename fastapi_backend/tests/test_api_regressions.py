"""One test per fault that was fixed, named after what a person would have seen."""
import pytest
from bson import ObjectId

from tests.conftest import PASSWORD

ORIGIN = {"Origin": "http://localhost:5173"}


def first(raw):
    return str(raw.questions.find_one({"title": "Question 0"})["_id"])


# ---- whose data is it

@pytest.mark.parametrize("path", ["/questions/{q}/solve", "/questions/{q}/solve.json", "/companies/acme-labs/questions/{q}/solve"])
def test_nobody_can_mark_a_question_for_someone_else(path, person, visitor, raw, company):
    ada, eve = person(), person("eve@example.com")
    path = path.format(q=first(raw))
    body = {"user_id": ada.id}
    assert visitor().post(path, params=body, json=body, headers={"X-CSRF-Token": "x"}).status_code == 401
    assert eve.post(path, params=body, json=body).status_code == 200
    assert raw.user_questions.count_documents({"user_id": ObjectId(ada.id)}) == 0
    assert raw.user_questions.count_documents({"user_id": ObjectId(eve.id), "solved": True}) == 1

    ada.post(path, json={})
    assert eve.request("DELETE", path, params=body, json=body).status_code == 200
    assert raw.user_questions.find_one({"user_id": ObjectId(ada.id)})["solved"] is True


def test_nobody_can_reset_someone_elses_progress(person, visitor, raw, company):
    ada, eve = person(), person("eve@example.com")
    ada.post(f"/questions/{first(raw)}/solve", json={})
    body = {"user_id": ada.id}
    assert visitor().post("/users/reset_progress", json=body, headers={"X-CSRF-Token": "x"}).status_code == 401
    assert eve.post("/users/reset_progress", json=body).status_code == 204
    assert raw.user_questions.count_documents({"solved": True}) == 1
    assert ada.post("/users/reset_progress.json", json={}).status_code == 204
    assert raw.user_questions.count_documents({}) == 0


def test_solved_marks_are_only_shown_to_their_owner(person, visitor, raw, company):
    ada = person()
    ada.post(f"/questions/{first(raw)}/solve", json={})
    paths = ["/companies/acme-labs/questions.json", "/companies/acme-labs/questions?limit=100", f"/questions/{first(raw)}"]

    def solved(browser, path):
        r = browser.get(path, params={"user_id": ada.id, **({"limit": 100} if "limit" in path else {})})
        assert r.status_code == 200, r.text
        d = r.json()
        rows = d if isinstance(d, list) else d.get("questions", [d])
        return sum(bool(q.get("solved")) for q in rows)

    for path in paths:
        assert solved(ada, path) == 1, path
        assert solved(visitor(), path) == 0, path


def test_random_question_uses_the_session(person, visitor, raw, company):
    ada = person()
    for path in ["random", "random.json", "simple-random.json"]:
        url = f"/companies/acme-labs/questions/{path}"
        assert visitor().get(url, params={"user_id": ada.id}).status_code == 401
        assert ada.get(url, params={"timeframe": "all_time"}).status_code == 200, path


def test_calls_that_cost_money_or_change_data_need_a_login(visitor, person, raw, company, outside):
    v = visitor()
    v.headers["X-CSRF-Token"] = "x"
    for path in [f"/questions/{first(raw)}/chat", f"/questions/{first(raw)}/chat.json", "/companies/acme-labs/refresh", "/patterns/reload"]:
        assert v.post(path, json={"message": "hi"}).status_code == 401, path
    assert person().post("/patterns/reload").status_code == 403
    assert outside == []


def test_profile_update_never_returns_secrets(person, raw):
    ada = person()
    r = ada.patch("/users/me", json={"timezone": "Asia/Kolkata", "security_question_id": 1, "security_answer": "Pune"})
    assert r.status_code == 200, r.text
    assert r.json()["timezone"] == "Asia/Kolkata"
    assert not [k for k in r.json() if "hash" in k or "password" in k or "groq" in k]
    # Saving the same values again is fine
    assert ada.patch("/users/me", json={"timezone": "Asia/Kolkata"}).status_code == 200


# ---- sessions

def test_csrf_refusal_is_a_readable_403(person):
    ada = person()
    token = ada.headers.pop("X-CSRF-Token")
    for headers, reason in [({}, "CSRF token missing"), ({"X-CSRF-Token": "wrong"}, "CSRF token mismatch")]:
        r = ada.patch("/users/me", json={"timezone": "UTC"}, headers={**ORIGIN, **headers})
        assert (r.status_code, r.json()["detail"]) == (403, reason)
        assert r.headers["access-control-allow-origin"] == ORIGIN["Origin"]
    assert ada.patch("/users/me", json={"timezone": "UTC"}, headers={"X-CSRF-Token": token}).status_code == 200


def test_csrf_token_must_come_with_its_cookie(person):
    ada = person()
    del ada.cookies["csrf_token"]
    assert ada.patch("/users/me", json={"timezone": "UTC"}).status_code == 403


def test_refresh_keeps_other_tabs_working(person):
    ada = person()
    r = ada.post("/auth/refresh", json={})
    assert r.json()["csrf_token"] == ada.headers["X-CSRF-Token"]
    assert ada.patch("/users/me", json={"timezone": "UTC"}).status_code == 200


def test_sign_in_and_sign_up_answer_with_the_csrf_token(person, visitor):
    ada = person()
    r = visitor().post("/users/sign_in.json", json={"email": ada.email, "password": PASSWORD})
    assert r.status_code == 200 and r.json()["csrf_token"]
    assert "encrypted_password" not in r.json()


def test_log_out_clears_the_cookies(person):
    ada = person()
    assert ada.delete("/users/sign_out.json").status_code == 204
    assert not dict(ada.cookies)
    assert ada.get("/users/current.json").status_code == 401


def test_password_reset_logs_out_everywhere(person, visitor):
    ada = person()
    ada.patch("/users/me", json={"security_question_id": 1, "security_answer": "Pune"})
    r = visitor().post("/auth/forget-password/verify.json", json={"email": ada.email, "security_answer": "Pune", "new_password": "new password"})
    assert r.status_code == 200, r.text
    assert ada.post("/auth/refresh", json={}).status_code == 401


def test_sign_up_checks_before_saving(visitor, raw):
    for body in [{"email": "not-an-email", "password": PASSWORD}, {"email": "a@example.com", "password": "123"}]:
        assert visitor().post("/users.json", json=body).status_code == 422
    assert raw.users.count_documents({}) == 0
    r = visitor().post("/users.json", json={"email": "a@example.com", "password": PASSWORD, "timezone": "Asia/Kolkata"})
    assert r.json()["timezone"] == "Asia/Kolkata"


def test_password_guessing_is_slowed_without_blocking_the_app(visitor):
    v = visitor()
    codes = [v.post("/users/sign_in.json", json={"email": "a@example.com", "password": "guess"}, headers=ORIGIN) for _ in range(11)]
    assert [r.status_code for r in codes] == [401] * 10 + [429]
    assert codes[-1].headers["access-control-allow-origin"] == ORIGIN["Origin"]
    assert v.get("/companies").status_code == 200


# ---- questions

@pytest.mark.parametrize("sort", ["priority", "frequency", "difficulty", "acceptance", "recency"])
def test_pages_show_every_question_once(sort, visitor, company):
    seen, cursor = [], None
    for _ in range(10):
        r = visitor().get("/companies/acme-labs/questions", params={"limit": 4, "sort": sort, **({"cursor": cursor} if cursor else {})})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["total_count"] == 25
        seen += [q["id"] for q in d["questions"]]
        cursor = d.get("next_cursor")
        if not cursor:
            break
    assert len(seen) == len(set(seen)) == 25


def test_bad_cursor_and_symbols_in_search_are_safe(visitor, company):
    v = visitor()
    assert v.get("/companies/acme-labs/questions", params={"cursor": "zz"}).status_code == 400
    assert v.get("/companies/acme-labs/questions", params={"q": "C++ ("}).json()["questions"] == []
    assert v.get("/companies/Acme (Labs)").status_code == 200


def test_public_pages_stay_public(visitor, raw, company):
    for path in ["/companies", "/companies/acme-labs", "/companies/acme-labs/topics", f"/questions/{first(raw)}", "/ping", "/health"]:
        assert visitor().get(path).status_code == 200, path


def test_editing_topics_keeps_the_company_page_working(admin, visitor, raw, company):
    q = first(raw)
    r = admin.patch(f"/api/admin/questions/{q}", json={"topics": [{"name": "Graph", "slug": "graph"}, {"name": "Stack"}]})
    assert r.status_code == 200, r.text
    assert raw.questions.find_one({"_id": ObjectId(q)})["topics"] == "Graph, Stack"


def test_topics_saved_as_a_list_by_the_old_version_still_load(visitor, person, raw, company):
    q = first(raw)
    raw.questions.update_one({"_id": ObjectId(q)}, {"$set": {"topics": [{"name": "Graph"}, "Stack"]}})
    v = visitor()
    assert v.get(f"/questions/{q}").json()["topics"] == "Graph, Stack"
    for path in ["/companies/acme-labs/questions.json", "/companies/acme-labs/questions?limit=100", "/companies/acme-labs/topics"]:
        r = v.get(path)
        assert r.status_code == 200, (path, r.text)
        assert "Graph" in r.text
    ada = person()
    ada.post(f"/questions/{q}/solve", json={})
    assert ada.get("/analytics/user/stats").status_code == 200


def test_timer_reset(person, raw, company):
    ada, q = person(), first(raw)
    assert ada.post("/timer/reset", json={"question_id": q}).json()["elapsed_seconds"] == 0
    assert raw.user_questions.count_documents({}) == 0
    ada.post("/timer/start", json={"question_id": q})
    raw.user_questions.update_one({}, {"$set": {"time_spent_seconds": 90, "solved": True}})
    r = ada.post("/timer/reset", json={"question_id": q})
    assert (r.json()["is_running"], r.json()["elapsed_seconds"]) == (False, 0)
    assert ada.get(f"/timer/{q}/state").json()["elapsed_seconds"] == 0
    assert raw.user_questions.find_one({})["solved"] is True


# ---- tutor

def test_ai_budget_is_reachable_and_counts(person, admin, raw, company):
    ada = person()
    before = ada.get("/questions/rate-budget")
    assert before.status_code == 200, before.text
    assert ada.post(f"/questions/{first(raw)}/chat.json", json={"message": "hi"}).status_code == 200
    after = ada.get("/questions/rate-budget").json()
    assert after["requests_remaining"] == before.json()["requests_remaining"] - 1
    assert after["tokens_remaining"] == before.json()["tokens_remaining"] - 100
    assert admin.get("/questions/rate-budget").status_code == 200


def test_quick_chat_stops_at_the_daily_limit(person, raw, company, outside):
    ada = person()
    ada.post(f"/questions/{first(raw)}/chat", json={"message": "hi"})
    raw.rate_limits.update_many({}, {"$set": {"requests_made": 30}})
    outside.clear()
    assert ada.post(f"/questions/{first(raw)}/chat", json={"message": "hi"}).status_code == 429
    assert outside == []
    assert ada.post("/questions/not-an-id/chat", json={}).status_code in (404, 429)


def test_unlocking_a_hint_answers(person, raw, company):
    r = person().post(f"/questions/{first(raw)}/hints/1/unlock", json={})
    assert r.status_code == 200, r.text


# ---- admin

def test_admin_actions_appear_in_the_log(admin, raw, company):
    admin.patch(f"/api/admin/questions/{first(raw)}", json={"difficulty": "HARD"})
    admin.post(f"/api/admin/questions/{first(raw)}/mark-removed", json={"reason": "test"})
    r = admin.get("/api/admin/audit-logs")
    assert r.status_code == 200, r.text
    assert len(r.json()["logs"]) == 2
    assert len(admin.get("/api/admin/audit-logs", params={"actor": admin.id}).json()["logs"]) == 2


def test_adding_slugs_works(admin, raw, company):
    raw.questions.update_one({"title": "Question 0"}, {"$unset": {"titleSlug": ""}})
    r = admin.post("/api/admin/migrate/slugs")
    assert r.status_code == 200, r.text
    assert raw.questions.find_one({"title": "Question 0"})["titleSlug"] == "question-0"
