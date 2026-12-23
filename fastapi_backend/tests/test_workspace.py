"""Drafts across devices, saved versions, how an attempt ended, and what a replay is built from."""
from bson import ObjectId


def qid(raw, n=0):
    return str(raw.questions.find_one({"title": f"Question {n}"})["_id"])


def url(raw, tail="workspace", n=0):
    return f"/questions/{qid(raw, n)}/{tail}"


def test_two_devices_cannot_silently_overwrite_each_other(person, raw, company):
    laptop = person()
    assert laptop.get(url(raw)).json()["version"] == 0
    first = laptop.put(url(raw), json={"base_version": 0, "code": "v1", "notes": "n"}).json()
    assert (first["version"], first["code"]) == (1, "v1")
    second = laptop.put(url(raw), json={"base_version": 1, "code": "from laptop"}).json()
    assert second["version"] == 2 and second["notes"] == "n"

    stale = laptop.put(url(raw), json={"base_version": 1, "code": "from phone"})
    assert stale.status_code == 409
    assert stale.json()["current"]["code"] == "from laptop"
    assert laptop.get(url(raw)).json()["code"] == "from laptop"
    # Sending what is already there changes nothing and is not a conflict.
    assert laptop.put(url(raw), json={"base_version": 2, "code": "from laptop"}).json()["version"] == 2


def test_the_first_approach_is_kept_as_written(person, raw, company):
    ada = person()
    ada.put(url(raw), json={"base_version": 0, "approach_initial": "try every pair"})
    r = ada.put(url(raw), json={"base_version": 1, "approach_initial": "rewritten history", "approach_revised": "use a map"})
    assert (r.json()["approach_initial"], r.json()["approach_revised"]) == ("try every pair", "use a map")
    kinds = [e["kind"] for e in ada.get(url(raw, "timeline")).json()["events"]]
    assert kinds == ["opened", "approach_initial", "approach_revised"]


def test_drafts_and_versions_belong_to_their_owner(person, raw, company):
    ada, eve = person(), person("eve@example.com")
    ada.put(url(raw), json={"base_version": 0, "code": "secret"})
    a = ada.post(url(raw, "snapshots"), json={"code": "a = 1\n"}).json()
    b = ada.post(url(raw, "snapshots"), json={"code": "a = 2\n", "label": "second", "time_complexity": "O(n)"}).json()
    assert eve.get(url(raw)).json()["code"] == ""
    assert eve.get(url(raw, "snapshots")).json() == {"snapshots": []}
    assert eve.get("/snapshots/compare", params={"before": a["id"], "after": b["id"]}).status_code == 404
    assert eve.delete(f"/snapshots/{a['id']}").status_code == 204
    assert len(ada.get(url(raw, "snapshots")).json()["snapshots"]) == 2

    diff = ada.get("/snapshots/compare", params={"before": a["id"], "after": b["id"]}).json()
    assert "-a = 1" in diff["code_diff"] and "+a = 2" in diff["code_diff"]
    assert "not run or verified" in diff["note"]


def test_how_an_attempt_ended_is_recorded_once(person, raw, company):
    ada = person()
    body = {"outcome": "stuck", "seconds": 300, "client_key": "abc"}
    first = ada.post(url(raw, "attempts/finish"), json=body).json()
    again = ada.post(url(raw, "attempts/finish"), json=body).json()
    assert first["id"] == again["id"] and first["outcome"] == "stuck"
    assert raw.attempts.count_documents({}) == 1
    assert raw.user_questions.count_documents({"solved": True}) == 0


def test_independent_and_assisted_solves_are_told_apart(person, raw, company):
    ada = person()
    alone = ada.post(url(raw, "attempts/finish", 0), json={"outcome": "solved", "seconds": 600}).json()
    ada.post(url(raw, "hints/1/unlock", 1), json={})
    ada.post(url(raw, "hints/2/unlock", 1), json={})
    helped = ada.post(url(raw, "attempts/finish", 1), json={"outcome": "solved"}).json()
    assert (alone["outcome"], helped["outcome"], helped["max_level"]) == ("solved_independent", "solved_assisted", 2)
    record = raw.user_questions.find_one({"question_id": ObjectId(alone["question_id"])})
    assert record["solved"] is True and record["time_spent_seconds"] == 600


def test_resetting_progress_clears_drafts_too(person, raw, company):
    ada = person()
    ada.put(url(raw), json={"base_version": 0, "code": "x"})
    ada.post(url(raw, "snapshots"), json={"code": "x"})
    assert ada.post("/users/reset_progress", json={}).status_code == 204
    assert ada.get(url(raw)).json()["version"] == 0
    assert raw.session_events.count_documents({}) == raw.code_snapshots.count_documents({}) == 0
