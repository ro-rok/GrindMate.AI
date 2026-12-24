"""Preparation, the daily plan, revisions, the knowledge map, practice exercises and the notebook."""
import json
from datetime import timedelta

from bson import ObjectId

from app.core.clock import utcnow
from app.learning import map as knowledge_map
from app.learning import prep, review

PEOPLE_DAY = lambda days: (utcnow().date() + timedelta(days=days)).isoformat()


def catalog(raw, company, problems):
    """problems: [(title, topics, frequency, difficulty)] listed by `company`."""
    found = raw.companies.find_one({"slug": company.lower()})
    cid = found["_id"] if found else raw.companies.insert_one({"name": company, "slug": company.lower()}).inserted_id
    ids = {}
    for title, topics, frequency, difficulty in problems:
        slug = title.lower().replace(" ", "-")
        doc = raw.problems.find_one({"slug": slug})
        pid = doc["_id"] if doc else raw.problems.insert_one({
            "title": title, "slug": slug, "topics": topics, "difficulty": difficulty, "patterns": [], "removed": False,
            "statement": f"Statement of {title}. Constraints: 1 <= n <= 100000", "link": f"https://leetcode.com/problems/{slug}/"}).inserted_id
        raw.associations.insert_one({"company_id": cid, "problem_id": pid, "timeframe": "all_time", "frequency": frequency, "active": True})
        ids[title] = str(pid)
    return ids


def finish(browser, pid, outcome="solved", levels=0):
    for level in range(1, levels + 1):
        assert browser.post(f"/questions/{pid}/hints/{level}/unlock", json={}).status_code == 200
    r = browser.post(f"/questions/{pid}/attempts/finish", json={"outcome": outcome, "seconds": 60})
    assert r.status_code == 200, r.text
    return r.json()


# ---- companies ----

def test_combined_preparation_explains_its_order_and_keeps_frequencies_apart(person, raw):
    ids = catalog(raw, "Acme", [("Shared", "Array", 40, "EASY"), ("Only Acme", "Array", 90, "EASY")])
    catalog(raw, "Globex", [("Shared", "Array", 3, "EASY"), ("Only Globex", "Graph", 5, "HARD")])
    ada = person()
    finish(ada, ids["Shared"])
    data = ada.get("/prep/companies", params={"companies": "acme,globex"}).json()
    first = data["problems"][0]
    assert first["title"] == "Shared" and first["coverage"] == 2 and first["solved"] is True
    assert "Listed by 2 of 2" in first["why"]
    assert sorted(c["frequency"] for c in first["listed_by"]) == [3, 40], "kept per company, never summed"
    assert data["overlap"] == [{"a": "Acme", "b": "Globex", "shared": 1}] and data["shared_by_all"] == 1
    assert [(c["name"], c["total"], c["solved"], c["only_here"]) for c in data["companies"]] == [("Acme", 2, 1, 1), ("Globex", 2, 1, 1)]
    assert "not a probability" in data["note"]
    assert ada.get("/prep/companies", params={"companies": "nobody"}).status_code == 404


def test_ties_share_a_place():
    rows = [{"id": "a", "frequency": 5}, {"id": "b", "frequency": 5}, {"id": "c", "frequency": 1}]
    assert prep.percentiles(rows) == {"a": 1.0, "b": 1.0, "c": 1 / 3}


# ---- the daily plan and revision ----

def test_the_plan_fits_the_time_and_puts_due_revisions_first(person, raw):
    ids = catalog(raw, "Acme", [(f"P{i}", "Array", i, "MEDIUM") for i in range(8)])
    ada = person()
    finish(ada, ids["P0"], levels=4)
    raw.review_items.update_one({}, {"$set": {"due_on": PEOPLE_DAY(-10)}})
    plan = ada.post("/prep/queue", json={"minutes": 60, "companies": ["acme"]}).json()
    first = plan["items"][0]
    assert first["kind"] == "revision" and "level 3" in first["reason"]
    assert all(i["reason"] for i in plan["items"])
    assert plan["planned_minutes"] <= 60 and len(plan["items"]) >= 2
    assert ada.get("/prep/queue").json()["items"] == plan["items"], "the same plan all day"


def test_plan_items_can_be_removed_or_put_off_and_stay_so_after_regenerating(person, raw):
    catalog(raw, "Acme", [(f"P{i}", "Array", i, "EASY") for i in range(8)])
    ada = person()
    plan = ada.post("/prep/queue", json={"minutes": 40, "companies": ["acme"]}).json()
    gone = plan["items"][0]["question_id"]
    assert gone not in [i["question_id"] for i in ada.post(f"/prep/queue/{gone}", json={"action": "remove"}).json()["items"]]
    again = ada.post("/prep/queue", json={"minutes": 40, "companies": ["acme"]}).json()
    assert gone not in [i["question_id"] for i in again["items"]]
    done = again["items"][0]["question_id"]
    finish(ada, done)
    assert {i["question_id"]: i["status"] for i in ada.get("/prep/queue").json()["items"]}[done] == "done"


def test_the_revision_rule():
    steps = (3, 7, 21)
    assert review.schedule(0, "solved", 0, steps)[:2] == (1, 3)
    assert review.schedule(1, "solved", 1, steps)[:2] == (2, 7)
    assert review.schedule(3, "solved", 0, steps)[:2] == (3, 21)
    assert review.schedule(2, "solved", 3, steps)[:2] == (2, 7)
    assert review.schedule(3, "solved", 6, steps)[:2] == (0, 3)
    assert review.schedule(3, "stuck", 0, steps)[:2] == (0, 1)


def test_learners_choose_their_own_steps(person, raw):
    ids = catalog(raw, "Acme", [("P", "Array", 1, "EASY")])
    ada = person()
    assert ada.patch("/users/me", json={"review_intervals": [2, 5]}).status_code == 200
    finish(ada, ids["P"])
    board = ada.get("/review").json()
    assert board["intervals"] == [2, 5] and board["upcoming"][0]["goal"] == "Solve it again without solution help."
    assert ada.post(f"/review/{ids['P']}/postpone", json={"days": 9}).status_code == 200


# ---- the knowledge map ----

def test_paths_only_list_a_topic_after_what_it_builds_on():
    for node in knowledge_map.NODES:
        seen, stack = set(), list(node["prerequisites"])
        while stack:
            ref = stack.pop()
            assert ref != node["id"], "prerequisites form a loop"
            if ref not in seen:
                seen.add(ref)
                stack += knowledge_map.BY_ID[ref]["prerequisites"]
    for path in knowledge_map.PATHS:
        for position, ref in enumerate(path["nodes"]):
            for needed in knowledge_map.BY_ID[ref]["prerequisites"]:
                assert needed not in path["nodes"][position:], (path["id"], ref, needed)


def test_topic_state_follows_the_evidence(person, raw):
    ids = catalog(raw, "Acme", [(f"P{i}", "Hash Table", i, "EASY") for i in range(3)])
    ada = person()
    state = lambda: {n["id"]: n["state"] for n in ada.get("/learning/map").json()["nodes"]}["hashing"]
    assert state() == "unassessed"
    finish(ada, ids["P0"], "stuck")
    assert state() == "needs_help"
    finish(ada, ids["P1"])
    assert state() == "practising"
    finish(ada, ids["P2"])
    assert state() == "independent"
    assert len(ada.get("/learning/paths").json()["paths"]) == 3


# ---- practice ----

def test_a_blind_challenge_gives_nothing_away_until_answered(person, raw):
    catalog(raw, "Acme", [("Mystery", "Sliding Window, Hash Table", 1, "MEDIUM")])
    ada = person()
    r = ada.post("/practice/pattern-challenges", json={})
    assert r.status_code == 201, r.text
    body = r.json()
    assert "labels" not in body and "topics" not in body and "Sliding Window" in body["choices"]
    answer = ada.post(f"/practice/pattern-challenges/{body['id']}/answer", json={"guess": "sliding window"}).json()
    assert answer["matched"] is True and "Hash Table" in answer["labels"]
    second = ada.post(f"/practice/pattern-challenges/{body['id']}/answer", json={"guess": "Graph"}).json()
    assert second["guess"] == "sliding window", "the first answer stands"


def test_a_repeated_constraint_is_rejected_and_the_expected_answer_is_held_back(person, raw, outside):
    ids = catalog(raw, "Acme", [("P", "Array", 1, "EASY")])
    ada = person()
    shape = {"question_for_learner": "How does your approach change?", "expected_shift": "Sorting is no longer affordable."}
    outside.replies.append(json.dumps({"new_constraint": "1 <= n <= 100000", **shape}))  # the original, repeated
    outside.replies.append(json.dumps({"new_constraint": "The array arrives as a stream and cannot be stored.", **shape}))
    r = ada.post(f"/questions/{ids['P']}/challenges/constraint", json={})
    assert r.status_code == 201, r.text
    assert "stream" in r.json()["new_constraint"] and "expected_shift" not in r.text
    after = ada.post(f"/practice/constraints/{r.json()['id']}/answer", json={"answer": "Keep a running total."}).json()
    assert after["expected_shift"].startswith("Sorting") and "not been verified" in after["note"]


def test_unusable_model_output_is_an_error_not_a_feature(person, raw, outside):
    ids = catalog(raw, "Acme", [("P", "Array", 1, "EASY")])
    outside.replies.extend(["not json", '{"cases": []}'])
    r = person().post(f"/questions/{ids['P']}/edge-cases/suggest", json={})
    assert r.status_code == 502 and raw.challenges.count_documents({}) == 0


def test_edge_cases_keep_prediction_and_observation_apart(person, raw, outside):
    ids = catalog(raw, "Acme", [("P", "Array", 1, "EASY")])
    ada, eve = person(), person("eve@example.com")
    outside.replies.append(json.dumps({"cases": [{"input": "[]", "why_it_matters": "Empty input", "predicted_output": "0"}]}))
    case = ada.post(f"/questions/{ids['P']}/edge-cases/suggest", json={}).json()["cases"][0]
    assert (case["source"], case["ai_predicted_output"], case["observed_result"]) == ("ai", "0", "not_run")
    seen = {"observed_result": "failed", "observed_output": "-1"}
    assert eve.patch(f"/practice/edge-cases/{case['id']}", json=seen).status_code == 404
    updated = ada.patch(f"/practice/edge-cases/{case['id']}", json=seen).json()
    assert (updated["observed_output"], updated["ai_predicted_output"]) == ("-1", "0")


def test_gaps_in_an_explanation_bring_the_problem_back_sooner(person, raw, outside):
    ids = catalog(raw, "Acme", [("P", "Array", 1, "EASY")])
    ada = person()
    finish(ada, ids["P"])
    raw.review_items.update_one({}, {"$set": {"due_on": PEOPLE_DAY(21)}})
    verdict = lambda v: {"verdict": v, "comment": "because"}
    outside.replies.append(json.dumps({"main_idea": verdict("solid"), "correctness": verdict("gap"), "complexity": verdict("gap"),
                                       "assumptions": verdict("solid"), "edge_cases": verdict("unclear"), "summary": "Say why."}))
    r = ada.post(f"/questions/{ids['P']}/explanations", json={"main_idea": "one pass with a map", "feedback": True})
    assert r.status_code == 201, r.text
    assert r.json()["feedback"]["judged_by"] == "ai"
    assert raw.review_items.find_one({})["due_on"] <= PEOPLE_DAY(4)


# ---- the notebook ----

def test_observations_point_at_attempts_and_can_be_dismissed(person, raw):
    ids = catalog(raw, "Acme", [(f"P{i}", "Graph", i, "EASY") for i in range(2)])
    ada = person()
    finish(ada, ids["P0"], "stuck")
    assert ada.get("/memory/observations").json()["observations"] == [], "one attempt is not a pattern"
    finish(ada, ids["P1"], "abandoned")
    seen = ada.get("/memory/observations").json()["observations"]
    assert len(seen) == 1 and len(seen[0]["evidence"]) == 2 and seen[0]["evidence"][0]["attempt_id"]
    ada.patch(f"/memory/observations/{seen[0]['id']}", json={"status": "dismissed"})
    assert ada.get("/memory/observations").json()["observations"] == []


def test_a_suggested_mistake_becomes_a_card_only_once_confirmed(person, raw, outside):
    ids = catalog(raw, "Acme", [("P", "Array", 1, "EASY")])
    ada, eve = person(), person("eve@example.com")
    ada.put(f"/questions/{ids['P']}/workspace", json={"base_version": 0, "code": "for i in range(n+1): a[i]"})
    outside.replies.append(json.dumps({"mistakes": [{"title": "Loop runs one past the end", "category": "off_by_one",
                                                     "description": "range(n+1) reads a[n].", "correction": "Use range(n)."}]}))
    suggested = ada.post(f"/questions/{ids['P']}/mistakes/suggest", json={}).json()["mistakes"][0]
    assert (suggested["status"], suggested["source"]) == ("suggested", "ai")
    assert ada.post(f"/memory/mistakes/{suggested['id']}/flashcard", json={}).status_code == 409
    assert eve.patch(f"/memory/mistakes/{suggested['id']}", json={"status": "confirmed"}).status_code == 404
    ada.patch(f"/memory/mistakes/{suggested['id']}", json={"status": "confirmed"})
    card = ada.post(f"/memory/mistakes/{suggested['id']}/flashcard", json={}).json()
    assert "range(n)" in card["back"] and card["evidence"]["mistake_id"] == suggested["id"]
    assert ada.post(f"/memory/flashcards/{card['id']}/review", json={"result": "good"}).json()["due_on"] == PEOPLE_DAY(1)
    assert eve.get("/memory/flashcards").json() == {"due": [], "later": []}


def test_learning_records_are_removed_with_the_account(person, raw):
    ids = catalog(raw, "Acme", [("P", "Array", 1, "EASY")])
    ada = person()
    finish(ada, ids["P"], "stuck")
    ada.post("/memory/mistakes", json={"title": "Forgot empty", "question_id": ids["P"]})
    ada.post("/memory/flashcards", json={"front": "What?", "back": "This."})
    ada.post("/prep/queue", json={"companies": ["acme"]})
    assert ada.delete("/users/me").status_code == 204
    for name in ("attempts", "mistakes", "flashcards", "daily_queues", "review_items", "session_events"):
        assert raw[name].count_documents({"user_id": ObjectId(ada.id)}) == 0, name


def test_the_model_is_told_the_limits_its_reply_is_checked_against(person, raw, outside):
    ids = catalog(raw, "Acme", [("P", "Array", 1, "EASY")])
    case = {"input": "[]", "why_it_matters": "Empty input", "predicted_output": "0"}
    too_many = {"cases": [{**case, "input": f"[{n}]"} for n in range(7)]}
    outside.replies.extend([json.dumps(too_many), json.dumps({"cases": [case]})])
    assert person().post(f"/questions/{ids['P']}/edge-cases/suggest", json={}).status_code == 201
    first, second = [r["body"] for r in outside.requests if r["host"] == "api.groq.com"]
    assert '"maxItems": 4' in first["messages"][0]["content"]
    assert "cases: List should have at most 4 items" in second["messages"][-1]["content"]


def test_a_reply_groq_could_not_form_into_json_is_asked_for_again(person, raw, outside):
    ids = catalog(raw, "Acme", [("P", "Array", 1, "EASY")])
    ada, url = person(), f"/questions/{ids['P']}/edge-cases/suggest"
    refused = (400, {}, {"error": {"code": "json_validate_failed", "failed_generation": "secret detail"}})
    case = {"input": "[]", "why_it_matters": "Empty input", "predicted_output": "0"}
    outside.replies.extend([refused, json.dumps({"cases": [case]})])
    assert ada.post(url, json={}).status_code == 201
    outside.replies.extend([refused] * 3)
    r = ada.post(url, json={})
    assert r.status_code == 502 and "usable answer" in r.json()["detail"] and "secret detail" not in r.text
