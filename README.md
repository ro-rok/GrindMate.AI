# GrindMate.AI

<img src="./leetcode-tracker-frontend/public/logo-bg.webp" alt="GrindMate.AI Logo" class="logo"/>

A companion to LeetCode: find questions a company is reported to ask, try them there, and **take only the help
you need** here.

- **Six help levels**, enforced by the server: constraints, pattern, approach, pseudocode, skeleton, solution.
- **Company lists** with one record per problem, comparison across companies and a daily plan.
- **Memory of your practice:** saved drafts, attempt outcomes, revision dates, mistakes and flashcards.
- **Practice beyond solving:** blind pattern recognition, changed constraints, edge cases, explain-it-back,
  a timed interview with replay.
- **Free to run:** MongoDB and Groq's free tier. OpenAI and Anthropic only with your own key, billed to you.

GrindMate does not run or judge code, does not use Premium content, and predicts no hiring result.

**Status:** this is not deployed. Only Groq has had a small live check (OpenAI and Anthropic are tested with mocks), and no company data is included.
See the [feature status](docs/project/FEATURE_STATUS_MATRIX.md).

## Start

Python 3.12, Node 22 and MongoDB 8. Full steps: [docs/OPERATIONS.md](docs/OPERATIONS.md).

```bash
cd fastapi_backend && pip install -r requirements-dev.txt && uvicorn app.main:app --reload --port 8000
```
```bash
cd frontend && npm run dev
```

Set the variables from [`fastapi_backend/.env.example`](fastapi_backend/.env.example) in `fastapi_backend/.env` first.

## Layout

| Path | What |
|---|---|
| `fastapi_backend/` | The API |
| `frontend/` | The web app, no third-party packages |
| `docs/` | How it works and how to run it |
| `app/`, `config/`, `leetcode-tracker-frontend/` and related | The earlier Rails and React versions, kept for now |

## Documentation

[Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Security](docs/SECURITY.md) ·
[Help levels and prompts](docs/HINT_POLICY.md) · [Models, keys and limits](docs/LLM_PROVIDERS.md) ·
[Data sources](docs/DATASET_PROVENANCE.md) · [Evaluation](docs/EVALUATION.md) ·
[Operations](docs/OPERATIONS.md) · [Decisions](docs/project/DECISION_LOG.md) ·
[Limitations](docs/project/KNOWN_LIMITATIONS.md) · [Interview notes](docs/INTERVIEW_PREPARATION.md)

## Credits

Thanks to @liquidslr for the original company-wise LeetCode dataset and inspiration.

## License

MIT © Rohan Khanna
