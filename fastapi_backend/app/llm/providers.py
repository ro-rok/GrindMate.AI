"""
One call shape for three providers. Endpoints are fixed here; nothing a user sends can change them.
Effort words are passed to each provider's own control, which do not behave identically.
Provider error bodies are never passed on: they can quote parts of the request.
"""
from dataclasses import dataclass

import anthropic
import httpx

from ..config import get_settings
from .registry import Model

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENAI_URL = "https://api.openai.com/v1/responses"

# Room for reasoning plus the answer. Reasoning tokens count against the output limit.
OUTPUT_LIMIT = {"low": 2048, "medium": 3072, "high": 4096, "xhigh": 12000, "max": 16000}


@dataclass
class Result:
    text: str
    input_tokens: int
    output_tokens: int

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


class ProviderError(Exception):
    """kind: auth | rate_limit | unavailable | timeout | invalid | refused | truncated | bad_json"""

    MESSAGES = {
        "auth": "The model provider rejected the API key.",
        "rate_limit": "The model provider is at its rate limit. Try again shortly.",
        "unavailable": "The model provider is unavailable right now.",
        "timeout": "The model took too long to answer.",
        "invalid": "The provider refused the request. The model may not be available to this account.",
        "refused": "The model declined to answer this request.",
        "truncated": "The model ran out of room before finishing. Try a lower reasoning effort.",
        "bad_json": "The model did not give a usable answer. Try again.",
    }

    def __init__(self, kind: str, *, retry_after: float | None = None, tokens: int = 0):
        super().__init__(self.MESSAGES[kind])
        self.kind, self.message, self.retry_after, self.tokens = kind, self.MESSAGES[kind], retry_after, tokens

    @property
    def retryable(self) -> bool:
        return self.kind in ("rate_limit", "unavailable", "bad_json")


def _retry_after(headers) -> float | None:
    try:
        return float(headers.get("retry-after"))
    except (TypeError, ValueError):
        return None


def _status_error(status: int, headers) -> ProviderError:
    if status in (401, 403):
        return ProviderError("auth")
    if status == 429:
        return ProviderError("rate_limit", retry_after=_retry_after(headers))
    if status >= 500:
        return ProviderError("unavailable", retry_after=_retry_after(headers))
    return ProviderError("invalid")


def _error_code(response) -> str | None:
    try:
        return response.json()["error"]["code"]
    except (ValueError, KeyError, TypeError):
        return None


async def _post(url: str, key: str, body: dict) -> dict:
    try:
        async with httpx.AsyncClient(timeout=get_settings().llm_timeout_seconds, follow_redirects=False) as client:
            response = await client.post(url, json=body, headers={"Authorization": f"Bearer {key}"})
    except httpx.TimeoutException:
        raise ProviderError("timeout")
    except httpx.HTTPError:
        raise ProviderError("unavailable")
    if response.status_code != 200:
        # Groq's JSON mode reports a reply that was not valid JSON as a bad request. Asking again can work.
        if response.status_code == 400 and _error_code(response) == "json_validate_failed":
            raise ProviderError("bad_json")
        raise _status_error(response.status_code, response.headers)
    try:
        return response.json()
    except ValueError:
        raise ProviderError("unavailable")


async def _groq(model: Model, key: str, system: str, messages: list, effort: str, schema: dict | None) -> Result:
    body = {"model": model.id, "messages": [{"role": "system", "content": system}, *messages],
            "max_completion_tokens": OUTPUT_LIMIT[effort], "reasoning_effort": effort}
    if model.id.startswith("openai/"):
        body["include_reasoning"] = False
    else:
        body["reasoning_format"] = "hidden"
    if schema:
        body["response_format"] = {"type": "json_object"}
    data = await _post(GROQ_URL, key, body)
    try:
        choice, usage = data["choices"][0], data.get("usage") or {}
        text = choice["message"].get("content") or ""
    except (KeyError, IndexError, TypeError):
        raise ProviderError("unavailable")
    result = Result(text.strip(), int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0))
    if not result.total_tokens:
        result.input_tokens = int(usage.get("total_tokens") or 0)
    if not result.text:
        raise ProviderError("truncated" if choice.get("finish_reason") == "length" else "unavailable", tokens=result.total_tokens)
    return result


async def _openai(model: Model, key: str, system: str, messages: list, effort: str, schema: dict | None) -> Result:
    body = {"model": model.id, "instructions": system, "input": messages, "store": False,
            "reasoning": {"effort": effort}, "max_output_tokens": OUTPUT_LIMIT[effort]}
    if schema:
        body["text"] = {"format": {"type": "json_object"}}
    data = await _post(OPENAI_URL, key, body)
    usage = data.get("usage") or {}
    parts = [c for item in data.get("output") or [] if item.get("type") == "message" for c in item.get("content") or []]
    text = "".join(c.get("text", "") for c in parts if c.get("type") == "output_text").strip()
    result = Result(text, int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0))
    if any(c.get("type") == "refusal" for c in parts):
        raise ProviderError("refused", tokens=result.total_tokens)
    if data.get("status") == "incomplete" or not text:
        raise ProviderError("truncated", tokens=result.total_tokens)
    return result


async def _anthropic(model: Model, key: str, system: str, messages: list, effort: str, schema: dict | None) -> Result:
    output_config: dict = {"effort": effort}
    if schema:
        output_config["format"] = {"type": "json_schema", "schema": schema}
    # base_url is stated so an ANTHROPIC_BASE_URL in the environment cannot redirect a learner's key.
    client = anthropic.AsyncAnthropic(api_key=key, base_url="https://api.anthropic.com", max_retries=0,
                                      timeout=get_settings().llm_timeout_seconds)
    try:
        async with client.messages.stream(model=model.id, system=system, messages=messages,
                                          max_tokens=OUTPUT_LIMIT[effort] * 2, output_config=output_config) as stream:
            message = await stream.get_final_message()
    except anthropic.APITimeoutError:
        raise ProviderError("timeout")
    except anthropic.APIConnectionError:
        raise ProviderError("unavailable")
    except anthropic.APIStatusError as exc:
        raise _status_error(exc.status_code, exc.response.headers)
    finally:
        await client.close()
    usage = message.usage
    spent_in = usage.input_tokens + (usage.cache_read_input_tokens or 0) + (usage.cache_creation_input_tokens or 0)
    text = "".join(b.text for b in message.content if b.type == "text").strip()
    result = Result(text, spent_in, usage.output_tokens)
    if message.stop_reason == "schema_enforcement_failed":
        # The answer did not follow the required shape; the documentation says to discard it and that asking again can work.
        raise ProviderError("unavailable", tokens=result.total_tokens)
    if message.stop_reason == "refusal":
        raise ProviderError("refused", tokens=result.total_tokens)
    if message.stop_reason == "max_tokens" or not text:
        raise ProviderError("truncated", tokens=result.total_tokens)
    return result


ADAPTERS = {"groq": _groq, "openai": _openai, "anthropic": _anthropic}


async def complete(model: Model, key: str, system: str, messages: list, effort: str, schema: dict | None = None) -> Result:
    return await ADAPTERS[model.provider](model, key, system, messages, effort, schema)
