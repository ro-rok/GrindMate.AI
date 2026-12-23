"""Pick the model and key, reserve quota, call with bounded retries, record usage."""
import asyncio
import json
import random
import time
from dataclasses import dataclass
from datetime import timedelta

from bson import ObjectId

from ..config import get_settings
from ..core.clock import utcnow
from ..core.errors import AppError
from ..core.security import sha256
from . import keys, providers, quota
from .registry import PROVIDERS, Model, estimate_cost, find

MAX_ATTEMPTS = 3
MAX_WAIT = 6.0  # longer provider waits are reported to the learner, not slept through


@dataclass
class Selection:
    model: Model
    effort: str
    key: str
    own: bool  # the learner's key: billed to them, no free quota


def resolve(user, provider: str | None = None, model_id: str | None = None, effort: str | None = None) -> Selection:
    """An unavailable choice is an error. There is no silent switch to another model or payer."""
    settings, prefs = get_settings(), user.llm_preferences or {}
    provider = provider or prefs.get("provider") or "groq"
    model_id = model_id or prefs.get("model") or (settings.groq_default_model if provider == "groq" else None)
    model = find(provider, model_id or "")
    if not model:
        raise AppError(400, "Choose a tutor model in Settings.", code="model_unknown")
    effort = effort or (prefs.get("effort") if prefs.get("model") == model.id else None) or model.default_effort
    if effort not in model.efforts:
        raise AppError(400, f"{model.label} does not support “{effort}” effort.", code="effort_unsupported")
    own = keys.own_key(user, provider)
    if own:
        return Selection(model, effort, own, True)
    if provider != "groq" or not model.free:
        raise AppError(400, f"Add your {PROVIDERS[provider]} key in Settings to use {model.label}.", code="key_required")
    if not settings.groq_api_key:
        raise AppError(503, "The free tutor is not set up on this server. Add your own Groq key in Settings.", code="no_server_key")
    return Selection(model, effort, settings.groq_api_key, False)


def estimate_tokens(system: str, messages: list) -> int:
    characters = len(system) + sum(len(m["content"]) for m in messages)
    return characters // 4 + 900  # rough, then corrected from the provider's count


async def generate(db, user, *, system: str, messages: list, purpose: str, schema: dict | None = None,
                   selection: Selection | None = None) -> tuple[providers.Result, dict]:
    selection = selection or resolve(user)
    model, user_id = selection.model, str(user.id)
    fingerprint = sha256(json.dumps([model.id, selection.effort, system, messages]))
    async with quota.concurrency_slot(db, user_id, fingerprint):
        reservation = None
        if not selection.own:
            reservation = await quota.reserve_free(db, user_id, user.timezone, model.id, estimate_tokens(system, messages))
        started = time.monotonic()
        try:
            result = await _with_retries(selection, system, messages, schema)
        except providers.ProviderError as exc:
            if reservation:
                await (reservation.settle(exc.tokens) if exc.tokens else reservation.release())
            await _record(db, user_id, selection, purpose, exc.tokens, 0, started, exc.kind)
            raise _to_app_error(exc, selection)
        except BaseException:  # including cancellation when the learner leaves
            if reservation:
                await reservation.release()
            raise
        if reservation:
            await reservation.settle(result.total_tokens)
        await _record(db, user_id, selection, purpose, result.input_tokens, result.output_tokens, started, "ok")
    meta = {"provider": model.provider, "model": model.id, "effort": selection.effort, "own_key": selection.own,
            "input_tokens": result.input_tokens, "output_tokens": result.output_tokens,
            "latency_ms": int((time.monotonic() - started) * 1000)}
    return result, meta


async def _with_retries(selection: Selection, system, messages, schema):
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return await providers.complete(selection.model, selection.key, system, messages, selection.effort, schema)
        except providers.ProviderError as exc:
            wait = exc.retry_after if exc.retry_after is not None else 0.5 * 2 ** (attempt - 1) + random.random() / 4
            if not exc.retryable or attempt == MAX_ATTEMPTS or wait > MAX_WAIT:
                raise
            await asyncio.sleep(wait)


def _to_app_error(exc: providers.ProviderError, selection: Selection) -> AppError:
    status = {"auth": 400 if selection.own else 503, "rate_limit": 429, "timeout": 504, "refused": 422, "invalid": 502}.get(exc.kind, 502)
    message = exc.message
    if exc.kind == "auth" and selection.own:
        message = f"{PROVIDERS[selection.model.provider]} rejected your saved key. Replace it in Settings."
    headers = {"Retry-After": str(int(exc.retry_after or 30))} if exc.kind == "rate_limit" else None
    return AppError(status, message, code=f"provider_{exc.kind}", headers=headers)


async def _record(db, user_id, selection, purpose, input_tokens, output_tokens, started, outcome):
    """Counts and timings only: no prompts, replies or keys."""
    await db["llm_usage"].insert_one({
        "user_id": ObjectId(user_id), "provider": selection.model.provider, "model": selection.model.id,
        "effort": selection.effort, "own_key": selection.own, "purpose": purpose, "outcome": outcome,
        "input_tokens": input_tokens, "output_tokens": output_tokens,
        "estimated_cost_usd": estimate_cost(selection.model, input_tokens, output_tokens),
        "latency_ms": int((time.monotonic() - started) * 1000), "at": utcnow(), "expires_at": utcnow() + timedelta(days=90),
    })
