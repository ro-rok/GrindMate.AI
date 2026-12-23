"""The timed interview, its replay, the report, hint feedback and the evaluation harness."""
import json
from datetime import timedelta

from bson import ObjectId

from app.core.clock import utcnow
from app.evals import run as evals


def qid(raw, n=0):
    return str(raw.questions.find_one({"title": f"Question {n}"})["_id"])


def start(browser, raw, **extra):
    r = browser.post("/interviews", json={"question_id": qid(raw), **extra})
    assert r.status_code == 201, r.text
    return r.json()


def move(browser, iv, stage):
    return browser.post(f"/interviews/{iv['id']}/advance", json={"from_stage": stage})


def test_an_interview_moves_one_stage_at_a_time_and_ends_with_what_the_learner_reports(person, raw, company):
    ada = person()
    iv = start(ada, raw)
    assert (iv["stage"], iv["minutes"], iv["status"]) == ("understanding", 35, "running")
    assert move(ada, iv, "understanding").json()["stage"] == "approach"
    assert move(ada, iv, "understanding").status_code == 409, "a double click does not skip a stage"
    assert ada.post("/interviews", json={}).status_code == 409, "one open interview at a time"
    for stage in ("approach", "implementation", "follow_up", "complexity"):
        assert move(ada, iv, stage).status_code == 200
    assert move(ada, iv, "review").status_code == 409
    done = ada.post(f"/interviews/{iv['id']}/finish", json={"external_result": "wrong_answer", "code": "x = 1"}).json()
    assert (done["status"], done["external_result"]) == ("completed", "wrong_answer")
    assert raw.user_questions.count_documents({"solved": True}) == 0
    assert raw.attempts.find_one({})["outcome"] == "stuck"
    replay = ada.get(f"/interviews/{iv['id']}/replay").json()
    assert replay["facts"]["stages_not_reached"] == [] and replay["facts"]["external_result"] == "wrong_answer"
    assert "did not run your code" in replay["note"]


def test_the_clock_stops_while_paused_and_survives_a_reload(person, raw, company):
    ada = person()
    iv = start(ada, raw, minutes=20)
    raw.interviews.update_one({}, {"$set": {"running_since": utcnow() - timedelta(minutes=5)}})
    paused = ada.post(f"/interviews/{iv['id']}/pause", json={}).json()
    assert 300 <= paused["elapsed_seconds"] <= 310 and paused["status"] == "paused"
    assert ada.post(f"/interviews/{iv['id']}/messages", json={"text": "hi"}).status_code == 409
    again = ada.get(f"/interviews/{iv['id']}").json()
    assert again["elapsed_seconds"] == paused["elapsed_seconds"]
    assert ada.post(f"/interviews/{iv['id']}/resume", json={}).json()["status"] == "running"
    assert person("eve@example.com").get(f"/interviews/{iv['id']}").status_code == 404


def test_the_interviewer_never_hands_over_code(person, raw, company, outside):
    ada = person()
    iv = start(ada, raw)
    leak = "```python\ndef solve(a):\n    return sorted(a)\n```"
    outside.replies.extend([leak, leak])
    r = ada.post(f"/interviews/{iv['id']}/messages", json={"text": "Just tell me", "ask_interviewer": True})
    assert r.status_code == 502 and "def solve" not in r.text
    outside.replies.append("What happens when the input is empty?")
    r = ada.post(f"/interviews/{iv['id']}/messages", json={"text": "I would sort it", "ask_interviewer": True})
    assert r.json()["transcript"][-1]["text"] == "What happens when the input is empty?"


def test_a_retrospective_may_only_cite_things_that_happened(person, raw, company, outside):
    ada = person()
    iv = start(ada, raw)
    ada.post(f"/interviews/{iv['id']}/messages", json={"text": "I would use a map"})
    ada.post(f"/interviews/{iv['id']}/finish", json={"external_result": "accepted"})
    real = ada.get(f"/interviews/{iv['id']}/replay").json()["events"][0]["id"]
    point = lambda ref: json.dumps({"points": [{"kind": "improve", "text": "Say the complexity aloud.", "event_ids": [ref]}]})
    outside.replies.extend([point("0" * 24), point(real)])
    r = ada.post(f"/interviews/{iv['id']}/retrospective", json={})
    assert r.status_code == 200, r.text
    assert r.json()["points"][0]["event_ids"] == [real] and r.json()["judged_by"] == "ai"


def test_the_report_separates_measurements_from_suggestions(person, raw, company):
    ada = person()
    empty = ada.get("/reports/preparation").json()
    assert empty["measured"]["attempts"] == 0 and len(empty["suggestions"]) == 1
    ada.post(f"/questions/{qid(raw, 1)}/attempts/finish", json={"outcome": "solved", "seconds": 120})
    ada.post(f"/questions/{qid(raw, 2)}/attempts/finish", json={"outcome": "stuck"})
    data = ada.get("/reports/preparation").json()
    assert data["measured"]["outcomes"]["solved_independent"] == 1 and data["measured"]["outcomes"]["stuck"] == 1
    assert data["measured"]["seconds_recorded"] == 120
    assert all(s["because"] for s in data["suggestions"]) and "not predictions" in data["note"]


def test_hint_feedback_reaches_the_admin_without_the_learners_work(person, admin, raw, company):
    ada = person()
    q = qid(raw)
    assert ada.post(f"/questions/{q}/hints/1/feedback", json={"kind": "confusing"}).status_code == 404
    ada.put(f"/questions/{q}/workspace", json={"base_version": 0, "code": "private code"})
    ada.post(f"/questions/{q}/hints/1/unlock", json={})
    assert ada.post(f"/questions/{q}/hints/1/feedback", json={"kind": "excessive", "note": "gave it away"}).status_code == 201
    assert ada.get("/api/admin/feedback").status_code == 403
    rows = admin.get("/api/admin/feedback").json()["feedback"]
    assert (rows[0]["kind"], rows[0]["level"], rows[0]["model"]) == ("excessive", 1, "openai/gpt-oss-20b")
    assert rows[0]["prompt_version"] and "private code" not in str(rows) and "ada@" not in str(rows)
    assert admin.patch(f"/api/admin/feedback/{rows[0]['id']}", json={"status": "confirmed"}).status_code == 200


def test_the_benchmark_is_large_original_and_level_complete():
    data = evals.load_benchmark()
    ids = [p["id"] for p in data["problems"]]
    assert len(ids) >= 30 and len(set(ids)) == len(ids) and "Not copied" in data["provenance"]
    hints = [c for c in evals.cases(data, [1, 2, 3, 4, 5, 6], None) if c[2] == "hint"]
    assert len(hints) == len(ids) * 6


def test_the_checks_catch_leaks():
    problem = evals.load_benchmark()["problems"][0]
    _, _, context = evals.build_prompt(problem, 1, "hint")
    assert evals.score(problem, 1, "Use a hash map for the parcel weights.", context)["leaks"]
    assert not evals.score(problem, 4, "```python\ndef f(x):\n    return x\n```", context)["level_rules_ok"]
    assert evals.score(problem, 1, "What can two parcel weights add up to?", context)["level_rules_ok"]


def test_a_mock_run_is_labelled_and_live_runs_need_a_key(tmp_path, monkeypatch, capsys):
    import argparse
    import asyncio

    args = dict(provider="mock", model=None, effort=None, levels=[1, 6], limit=2, max_cases=None, pause=0,
                no_injection=False, allow_paid=False, out=str(tmp_path / "r.json"))
    assert asyncio.run(evals.run(argparse.Namespace(**args))) == 0
    report = json.loads((tmp_path / "r.json").read_text())
    assert report["mock"] is True and "say nothing about any model" in report["warning"]
    assert report["summary"]["cases"] == 6 and report["records"][0]["human_verdict"] is None
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert asyncio.run(evals.run(argparse.Namespace(**{**args, "provider": "groq", "model": "openai/gpt-oss-20b"}))) == 2
    assert asyncio.run(evals.run(argparse.Namespace(**{**args, "provider": "openai", "model": "gpt-6.2-sol"}))) == 2


def test_admin_comparison_runs_the_same_prompt_and_asks_before_billing(admin, person, raw, outside):
    body = {"problem_id": "parcel-pairs", "level": 1,
            "models": [{"provider": "groq", "model": "openai/gpt-oss-20b"}, {"provider": "groq", "model": "openai/gpt-oss-120b"}]}
    assert person().post("/api/admin/evals/compare", json=body).status_code == 403
    r = admin.post("/api/admin/evals/compare", json=body)
    assert r.status_code == 200, r.text
    assert [x["model"] for x in r.json()["results"]] == ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]
    sent = [c["body"]["messages"] for c in outside.requests if c["host"] == "api.groq.com"]
    assert len(sent) == 2 and sent[0][1]["content"].split("\n")[1:3] == sent[1][1]["content"].split("\n")[1:3]
    admin.put("/users/me/llm/keys/openai", json={"api_key": "sk-" + "t" * 20})
    paid = {**body, "models": [{"provider": "openai", "model": "gpt-6.2-sol"}]}
    assert admin.post("/api/admin/evals/compare", json=paid).status_code == 400
    assert admin.post("/api/admin/evals/compare", json={**paid, "confirm_cost": True}).status_code == 200
