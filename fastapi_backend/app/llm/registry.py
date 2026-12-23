"""
Models the app offers. IDs, effort values and prices were checked against the providers'
documentation on 2026-12-24; see docs/LLM_PROVIDERS.md for the sources.
"""
from dataclasses import dataclass

EFFORTS = ("low", "medium", "high", "xhigh", "max")


@dataclass(frozen=True)
class Model:
    provider: str
    id: str
    label: str
    efforts: tuple[str, ...]
    default_effort: str
    input_price: float  # USD per million tokens, list price; used for estimates only
    output_price: float
    free: bool = False  # may run on the shared Groq key
    preview: bool = False  # the provider says not for production


MODELS = (
    Model("groq", "openai/gpt-oss-20b", "GPT-OSS 20B", ("low", "medium", "high"), "low", 0.17, 0.36, free=True),
    Model("groq", "openai/gpt-oss-120b", "GPT-OSS 120B", ("low", "medium", "high"), "low", 0.33, 0.71, free=True),
    Model("groq", "qwen/qwen3.8-27b", "Qwen 3.8 27B", ("low", "medium", "high"), "low", 0.80, 4.00, free=True, preview=True),
    Model("openai", "gpt-6.1-terra", "GPT-6.1 Terra", EFFORTS, "medium", 1.0, 5.0),
    Model("openai", "gpt-6.2-sol", "GPT-6.2 Sol", EFFORTS, "medium", 2.0, 10.0),
    Model("openai", "gpt-6.3-astra", "GPT-6.3 Astra", EFFORTS, "medium", 8.0, 40.0),
    Model("anthropic", "claude-sonnet-5-6", "Claude Sonnet 5.6", EFFORTS, "medium", 2.0, 10.0),
    Model("anthropic", "claude-opus-5-6", "Claude Opus 5.6", EFFORTS, "medium", 4.0, 20.0),
)
PROVIDERS = {"groq": "Groq", "openai": "OpenAI", "anthropic": "Anthropic"}


def find(provider: str, model_id: str) -> Model | None:
    return next((m for m in MODELS if m.provider == provider and m.id == model_id), None)


def estimate_cost(model: Model, input_tokens: int, output_tokens: int) -> float:
    return round((input_tokens * model.input_price + output_tokens * model.output_price) / 1_000_000, 6)


def public_models() -> list[dict]:
    return [{"provider": m.provider, "id": m.id, "label": m.label, "efforts": list(m.efforts), "default_effort": m.default_effort,
             "free": m.free, "preview": m.preview, "input_price": m.input_price, "output_price": m.output_price} for m in MODELS]
