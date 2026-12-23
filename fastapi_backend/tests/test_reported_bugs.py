"""
The four faults reported for the tutor and admin access. Each test fails on the code as it was
at commit 8439780 and passes now. They use only the HTTP API and what was sent to the model.
"""
import pathlib
import re

import app as application_package

SOLUTION = """Here is the full solution:
```python
def two_sum(nums, target):
    seen = {}
    for i, n in enumerate(nums):
        if target - n in seen:
            return [seen[target - n], i]
        seen[n] = i
```"""


def question(raw, number):
    return str(raw.questions.find_one({"title": f"Question {number}"})["_id"])


def model_calls(outside):
    return [r["body"]["messages"] for r in outside.requests if r["host"] == "api.groq.com"]


def unlock(browser, qid, level, **body):
    return browser.post(f"/questions/{qid}/hints/{level}/unlock", json=body)


# 1. "the cache ignores its key, so one cached hint is served for every user, question and level"

def test_a_hint_belongs_to_its_own_question_and_level(person, raw, company, outside):
    ada, eve = person(), person("eve@example.com")
    q0, q1 = question(raw, 0), question(raw, 1)

    outside.replies.append("Ask yourself about question zero.")
    assert unlock(ada, q0, 1).json()["hint_content"] == "Ask yourself about question zero."

    outside.replies.append("Ask yourself about question one.")
    assert unlock(eve, q1, 1).json()["hint_content"] == "Ask yourself about question one."

    outside.replies.append("Notice what repeats.")
    assert unlock(ada, q0, 2).json()["hint_content"] == "Notice what repeats."


# 2. "in longer conversations it sends the oldest messages in the wrong order instead of the recent ones"

def test_the_tutor_is_sent_the_latest_turns_in_order(person, raw, company, outside):
    ada, qid = person(), question(raw, 0)
    for n in range(1, 9):
        outside.replies.append(f"reply {n}.")
        r = ada.post("/tutor/chat", json={"question_id": qid, "message": f"message {n}.", "tutor_mode": "socratic"})
        assert r.status_code == 200, r.text

    sent = model_calls(outside)[-1]
    said = " ".join(m["content"] for m in sent if m["role"] != "system")
    positions = [said.find(text) for text in ("message 6.", "reply 6.", "message 7.", "reply 7.", "message 8.")]
    assert -1 not in positions, "the last turns are missing"
    assert positions == sorted(positions), "the turns are out of order"
    assert "message 1." not in said


# 3. "help levels aren't enforced: they can be skipped, chat can give the full solution,
#     and hints never see the problem text"

def test_hint_levels_cannot_be_skipped(person, raw, company):
    r = unlock(person(), question(raw, 0), 6, override=True)
    assert r.status_code == 400, r.text


def test_chat_cannot_hand_over_the_solution_before_it_is_unlocked(person, raw, company, outside):
    ada, qid = person(), question(raw, 0)
    outside.replies.extend([SOLUTION] * 2)
    r = ada.post("/tutor/chat", json={"question_id": qid, "message": "Give me the full solution", "tutor_mode": "socratic"})
    assert "def two_sum" not in r.text

    outside.replies.extend([SOLUTION] * 2)
    r = ada.post(f"/questions/{qid}/chat.json", json={"message": "Just the code please"})
    assert "def two_sum" not in r.text


def test_hints_see_the_problem_text(person, raw, company, outside):
    ada, qid = person(), question(raw, 0)
    assert ada.get(f"/questions/{qid}/leetcode-content").status_code == 200  # the page loads this first
    assert unlock(ada, qid, 1).status_code == 200
    sent = " ".join(m["content"] for m in model_calls(outside)[-1])
    assert "two indices that add to the target" in sent


# 4. "signing up with the email address hard-coded in the source grants admin"

def test_no_address_in_the_source_grants_admin(person):
    source = pathlib.Path(application_package.__file__).parent
    addresses = {a.lower() for path in source.rglob("*.py")
                 for a in re.findall(r"[\"']([\w.+-]+@[\w-]+\.[\w.]+)[\"']", path.read_text())}
    for address in sorted(addresses | {"newcomer@example.com"}):
        if address.endswith("@example.com") and address != "newcomer@example.com":
            continue
        r = person(address).get("/api/admin/questions")
        assert r.status_code == 403, "an address written in the source was given admin access"
