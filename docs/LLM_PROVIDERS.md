# Models, keys and limits

The list is `app/llm/registry.py`. IDs, effort values and prices were checked against provider
documentation on 2026-12-24. They change; check again before relying on them.

| Provider | Model | Efforts | Shared free | USD per million in / out |
|---|---|---|---|---|
| Groq | `openai/gpt-oss-20b` (default) | low, medium, high | yes | 0.17 / 0.36 |
| Groq | `openai/gpt-oss-120b` | low, medium, high | yes | 0.33 / 0.71 |
| Groq | `qwen/qwen3.8-27b` (preview) | low, medium, high | yes | 0.80 / 4.00 |
| OpenAI | `gpt-6.1-terra`, `gpt-6.2-sol`, `gpt-6.3-astra` | low to max | no | 1/5, 2/10, 8/40 |
| Anthropic | `claude-sonnet-5-6`, `claude-opus-5-6` | low to max | no | 2/10, 4/20 |

Prices are used only for estimates. Sources: `console.groq.com/docs/models`, `/docs/deprecations`,
`/docs/rate-limits`; `developers.openai.com/api/docs/models`; `platform.claude.com/docs/en/about-claude/models/overview`.

The previous default, `llama-3.1-8b-instant`, is listed by Groq as shut down.

**Live checks:** the Groq adapter and its three free models were called on 2026-12-24 in a small run
(see [`EVALUATION.md`](EVALUATION.md)). The OpenAI and Anthropic adapters are tested against mocked HTTP
responses only.

## Keys and billing
- A learner may save a key per provider. It is encrypted, masked, and billed to them by the provider.
- Only Groq models marked free may use the server's key.
- An unavailable model or effort is an error. There is no silent change of model, provider or payer.
- One key per provider; keys are never rotated to get around a provider's limits.

## Limits and retries
A request is reserved atomically before the call and corrected afterwards; see [`SECURITY.md`](SECURITY.md)
for the numbers. At most 3 attempts; a provider wait longer than 6 seconds is reported to the learner
instead of being slept through.

## Adding a model
Add a line to the registry with the effort values the provider documents, then run the tests and a
bounded evaluation.
