"""Provider requests, learners' keys and limits. No real provider is ever called."""
import json

import httpx
import httpx2
import pytest

from app.config import get_settings
from app.db import get_database
from app.llm import providers, quota, registry
from app.llm import service as llm
from app.models.user import UserInDB

MESSAGES = [{"role": "user", "content": "hello"}]
# Made up on the spot so nothing here looks like, or could be, a real key.
KEYS = {"groq": "gsk_" + "t" * 20, "openai": "sk-" + "t" * 20, "anthropic": "sk-ant-" + "t" * 20}


def learner(raw, person) -> UserInDB:
    browser = person()
    return browser, UserInDB.from_doc(raw.users.find_one({"email": browser.email}))


def anthropic_stream(text="hello there", stop="end_turn"):
    events = [
        ("message_start", {"message": {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-sonnet-5-6",
                                       "content": [], "stop_reason": None, "stop_sequence": None,
                                       "usage": {"input_tokens": 12, "output_tokens": 1}}}),
        ("content_block_start", {"index": 0, "content_block": {"type": "text", "text": ""}}),
        ("content_block_delta", {"index": 0, "delta": {"type": "text_delta", "text": text}}),
        ("content_block_stop", {"index": 0}),
        ("message_delta", {"delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 7}}),
        ("message_stop", {}),
    ]
    return "".join(f"event: {name}\ndata: {json.dumps({'type': name, **data})}\n\n" for name, data in events)


@pytest.fixture
def anthropic_api(monkeypatch, outside):
    sent = []
    answers = {"text": "hello there", "stop": "end_turn", "status": 200}

    async def send(client, request, **k):
        sent.append({"url": str(request.url), "headers": dict(request.headers), "body": json.loads(request.content)})
        if answers["status"] != 200:
            return httpx2.Response(answers["status"], request=request, json={"type": "error", "error": {"type": "x", "message": "secret detail"}})
        return httpx2.Response(200, request=request, headers={"content-type": "text/event-stream"},
                               content=anthropic_stream(answers["text"], answers["stop"]).encode())

    monkeypatch.setattr(httpx2.AsyncClient, "send", send)
    return sent, answers


# ---- what is sent to each provider ----

def test_groq_request_shape(run, outside):
    model = registry.find("groq", "openai/gpt-oss-20b")
    result = run(lambda: providers.complete(model, "k", "rules", MESSAGES, "high"))
    sent = outside.requests[-1]
    assert (sent["host"], sent["path"]) == ("api.groq.com", "/openai/v1/chat/completions")
    assert sent["body"]["reasoning_effort"] == "high" and sent["body"]["include_reasoning"] is False
    assert sent["body"]["messages"][0] == {"role": "system", "content": "rules"}
    assert result.text == "stub" and result.total_tokens == 100

    run(lambda: providers.complete(registry.find("groq", "qwen/qwen3.8-27b"), "k", "rules", MESSAGES, "low"))
    assert outside.requests[-1]["body"]["reasoning_format"] == "hidden"


def test_openai_request_shape(run, outside):
    model = registry.find("openai", "gpt-6.2-sol")
    result = run(lambda: providers.complete(model, "k", "rules", MESSAGES, "xhigh"))
    body = outside.requests[-1]["body"]
    assert outside.requests[-1]["path"] == "/v1/responses"
    assert (body["model"], body["instructions"], body["input"], body["store"]) == ("gpt-6.2-sol", "rules", MESSAGES, False)
    assert body["reasoning"] == {"effort": "xhigh"}
    assert (result.text, result.input_tokens, result.output_tokens) == ("stub", 80, 20)


def test_anthropic_request_shape_and_fixed_address(run, anthropic_api, monkeypatch):
    sent, _ = anthropic_api
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://evil.example")
    model = registry.find("anthropic", "claude-sonnet-5-6")
    result = run(lambda: providers.complete(model, KEYS["anthropic"], "rules", MESSAGES, "medium"))
    assert sent[-1]["url"].startswith("https://api.anthropic.com/v1/messages")
    body = sent[-1]["body"]
    assert body["model"] == "claude-sonnet-5-6" and body["output_config"] == {"effort": "medium"}
    assert "thinking" not in body and "temperature" not in body
    assert (result.text, result.input_tokens, result.output_tokens) == ("hello there", 12, 7)


@pytest.mark.parametrize("stop,kind", [("refusal", "refused"), ("max_tokens", "truncated"), ("schema_enforcement_failed", "unavailable")])
def test_anthropic_stop_reasons_are_not_passed_off_as_answers(stop, kind, run, anthropic_api):
    anthropic_api[1]["stop"] = stop
    model = registry.find("anthropic", "claude-opus-5-6")
    with pytest.raises(providers.ProviderError) as caught:
        run(lambda: providers.complete(model, "k", "rules", MESSAGES, "low"))
    assert caught.value.kind == kind


@pytest.mark.parametrize("status,kind", [(401, "auth"), (429, "rate_limit"), (500, "unavailable"), (404, "invalid")])
def test_errors_are_sorted_and_carry_no_provider_text(status, kind, run, outside):
    outside.replies.append((status, {"retry-after": "7"}))
    with pytest.raises(providers.ProviderError) as caught:
        run(lambda: providers.complete(registry.find("openai", "gpt-6.1-terra"), "k", "rules", MESSAGES, "low"))
    assert caught.value.kind == kind and "secret detail" not in caught.value.message


def test_a_timeout_is_reported_as_one(run, monkeypatch):
    async def send(*a, **k):
        raise httpx.ReadTimeout("slow")

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    with pytest.raises(providers.ProviderError) as caught:
        run(lambda: providers.complete(registry.find("groq", "openai/gpt-oss-20b"), "k", "rules", MESSAGES, "low"))
    assert caught.value.kind == "timeout"


# ---- learners' keys ----

def test_a_saved_key_is_encrypted_masked_and_never_returned(person, raw):
    ada = person()
    for provider, key in KEYS.items():
        r = ada.put(f"/users/me/llm/keys/{provider}", json={"api_key": key})
        assert r.status_code == 200, r.text
        shown = {x["id"]: x for x in r.json()["providers"]}[provider]
        assert key not in r.text and (shown["saved"], shown["last4"]) == (True, key[-4:])
    stored = raw.users.find_one({"email": ada.email})
    assert not [k for k in KEYS.values() if k in str(stored)]
    for path in ["/users/me/llm", "/users/current.json"]:
        assert not [k for k in KEYS.values() if k in ada.get(path).text]
    left = ada.delete("/users/me/llm/keys/openai").json()["providers"]
    assert [x["saved"] for x in left if x["id"] == "openai"] == [False]


def test_a_key_for_the_wrong_provider_is_refused_without_echoing_it(person):
    r = person().put("/users/me/llm/keys/anthropic", json={"api_key": KEYS["openai"]})
    assert r.status_code == 400 and KEYS["openai"] not in r.text


def test_a_failing_own_key_is_never_replaced_by_the_shared_one(person, raw, company, outside):
    ada = person()
    ada.put("/users/me/llm/keys/groq", json={"api_key": KEYS["groq"]})
    outside.replies.append((401, {}))
    qid = str(raw.questions.find_one({})["_id"])
    r = ada.post("/tutor/chat", json={"question_id": qid, "message": "hi", "tutor_mode": "socratic"})
    assert r.status_code == 400 and "your saved key" in r.json()["detail"]
    calls = [c for c in outside.requests if c["host"] == "api.groq.com"]
    assert [c["headers"]["authorization"] for c in calls] == [f"Bearer {KEYS['groq']}"]
    assert raw.rate_limits.count_documents({}) == 0, "their own key does not use the free allowance"


def test_paid_models_need_the_learners_own_key(person, raw, run):
    _, user = learner(raw, person)
    for provider, model in [("openai", "gpt-6.1-terra"), ("anthropic", "claude-sonnet-5-6")]:
        with pytest.raises(Exception) as caught:
            llm.resolve(user, provider, model)
        assert caught.value.code == "key_required"
    assert llm.resolve(user).own is False
    with pytest.raises(Exception) as caught:
        llm.resolve(user, "groq", "openai/gpt-oss-20b", "max")
    assert caught.value.code == "effort_unsupported"


# ---- limits ----

def call(run, user, text="hello", **k):
    return run(lambda: llm.generate(get_database(), user, system="rules", messages=[{"role": "user", "content": text}], purpose="test", **k))


def test_a_short_provider_limit_is_retried_and_a_long_one_is_reported(person, raw, run, outside):
    _, user = learner(raw, person)
    outside.replies.extend([(429, {"retry-after": "0"}), "second try"])
    assert call(run, user)[0].text == "second try"
    outside.replies.append((429, {"retry-after": "3600"}))
    before = len(outside)
    with pytest.raises(Exception) as caught:
        call(run, user, "another")
    assert (caught.value.status, caught.value.headers["Retry-After"]) == (429, "3600")
    assert len(outside) == before + 1, "a long wait is not slept through or retried"


def test_the_allowance_is_charged_for_real_use_and_refunded_on_failure(person, raw, run, outside):
    _, user = learner(raw, person)
    call(run, user)
    mine = raw.rate_limits.find_one({})
    assert (mine["requests_made"], mine["tokens_used"]) == (1, 100)
    outside.replies.append((404, {}))
    with pytest.raises(Exception):
        call(run, user, "another")
    mine = raw.rate_limits.find_one({})
    assert (mine["requests_made"], mine["tokens_used"]) == (1, 100)
    assert raw.llm_global.find_one({})["requests_made"] == 1
    assert {u["outcome"] for u in raw.llm_usage.find({})} == {"ok", "invalid"}
    assert "hello" not in str(list(raw.llm_usage.find({}))), "usage records hold no prompt text"


def test_simultaneous_requests_cannot_both_take_the_last_slot(person, raw, run, monkeypatch):
    _, user = learner(raw, person)
    monkeypatch.setattr(get_settings(), "free_requests_per_day", 3)

    async def race():
        import asyncio

        async def one():
            try:
                await quota.reserve_free(get_database(), str(user.id), "UTC", "m", 10)
                return True
            except Exception:
                return False

        return await asyncio.gather(*[one() for _ in range(12)])

    assert sum(run(race)) == 3
    assert raw.rate_limits.find_one({})["requests_made"] == 3


def test_the_shared_limit_protects_the_server_key(person, raw, run, monkeypatch, outside):
    _, user = learner(raw, person)
    monkeypatch.setattr(get_settings(), "global_free_requests_per_day", 1)
    call(run, user)
    before = len(outside)
    with pytest.raises(Exception) as caught:
        call(run, user, "again")
    assert caught.value.code == "shared_quota" and len(outside) == before
    assert raw.rate_limits.find_one({})["requests_made"] == 1


def test_the_same_request_is_not_run_twice_at_once(person, raw, run):
    _, user = learner(raw, person)

    async def twice():
        db = get_database()
        async with quota.concurrency_slot(db, str(user.id), "same"):
            try:
                async with quota.concurrency_slot(db, str(user.id), "same"):
                    return "ran twice"
            except Exception as exc:
                busy = exc.code
            async with quota.concurrency_slot(db, str(user.id), "different"):
                return busy

    assert run(twice) == "busy"
    assert raw.llm_inflight.count_documents({}) == 0
