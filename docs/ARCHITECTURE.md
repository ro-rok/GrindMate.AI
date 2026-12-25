# Architecture

A modular monolith: one FastAPI service, one MongoDB database, one static web app.
No queue, cache server, vector store or agent framework.

```mermaid
flowchart LR
  B[Browser<br/>static HTML, CSS, ES modules] -- HTTPS, cookies + CSRF token --> A[FastAPI]
  A --> M[(MongoDB)]
  A -- tutor calls --> P[Groq / OpenAI / Anthropic]
  A -- problem text, cached --> L[LeetCode public GraphQL]
  A -- admin-triggered import --> G[GitHub list repository]
```

## Backend modules (`fastapi_backend/app`)

| Module | Responsibility |
|---|---|
| `routers/` | HTTP only: read input, call a module, shape the answer |
| `core/` | Clock and time zones, errors, hashing, tokens, client address |
| `middleware/` | CSRF, per-address limit, security headers, body size |
| `catalog/` | Canonical problems, approved sources, parsing, staged import, compare, rollback, migration |
| `tutor/` | The one path every tutor reply takes: policy, prompts, validation |
| `llm/` | Model registry, provider adapters, keys, quotas, structured output |
| `learning/` | Workspaces, attempts, review schedule, planning, map, practice, memory, interview, reports |
| `evals/` | Benchmark problems and the runner |

## Web app (`frontend`)

`build.mjs` writes static pages into `dist/` with no third-party packages. The signed-in app is one
page with a hash router. `src/app/live/` has one file per area. `src/assets/js/api.js` is the only
place that calls the backend. Every page carries a content security policy generated at build time.

## A tutor reply

```mermaid
sequenceDiagram
  participant U as Browser
  participant T as tutor/pipeline
  participant Q as llm/quota
  participant P as Provider
  U->>T: hint level n, or a chat message
  T->>T: load problem, check level n-1 is open
  T->>T: build prompt (learner text inside random tags)
  T->>Q: take a concurrency slot, reserve requests and tokens
  T->>P: call
  P-->>T: reply
  T->>T: level check; one rewrite; otherwise withhold
  T->>Q: settle actual tokens
  T-->>U: reply, or a clear error
```

## Data

```mermaid
erDiagram
  USERS ||--o{ WORKSPACES : has
  USERS ||--o{ ATTEMPTS : makes
  USERS ||--o{ INTERVIEWS : takes
  PROBLEMS ||--o{ ASSOCIATIONS : "listed in"
  COMPANIES ||--o{ ASSOCIATIONS : lists
  PROBLEMS ||--o{ WORKSPACES : about
  PROBLEMS ||--o{ ATTEMPTS : about
  ATTEMPTS ||--o| INTERVIEWS : records
  DATASET_SNAPSHOTS ||--o{ SNAPSHOT_ROWS : staged
  DATASET_SNAPSHOTS ||--o{ CATALOG_UNDO : journals
```

A problem exists once. A company list is a set of `associations` (company, problem, timeframe), so
solving a problem under one company solves it everywhere. Indexes, unique constraints and expiry
rules are declared in one place: `app/init_db.py`.

| Group | Collections |
|---|---|
| Accounts | `users`, `refresh_tokens`, `throttles` |
| Catalog | `problems`, `companies`, `associations`, `dataset_snapshots`, `snapshot_rows`, `catalog_undo`, `migration_archive`, `admin_audit_logs` |
| Learner work | `user_questions`, `workspaces`, `code_snapshots`, `attempts`, `session_events`, `review_items`, `daily_queues`, `observations`, `mistakes`, `flashcards`, `explanations`, `challenges`, `interviews`, `hint_feedback` |
| Tutor and model use | `hint_unlocks`, `hint_cache`, `chat_messages`, `tutor_sessions`, `rate_limits`, `llm_global`, `llm_inflight`, `llm_usage`, `eval_runs` |

The older `questions` collection is left in place after migration so it can be undone.

## Sync between browser and account

The browser keeps a local copy so work survives being offline. Each save names the version it was
based on. If the server has a newer one it answers 409 with that copy, and the learner chooses;
the copy not chosen is kept as a saved version. Attempts are finished with a client key, so a
retried request counts once. Times are stored in UTC; "today" follows the learner's time zone.

## Learning rules

All fixed rules, not model output, and shown to the learner:

- **Review:** 3, 7, 21 days by default (configurable). Alone: next step. Level 2-3: repeat the step.
  Level 4-6: back to the first step. Unfinished: tomorrow. `learning/review.py`.
- **Knowledge map:** unassessed, needs help, practising, independent; from recorded attempts only. `learning/map.py`.
- **Company ranking:** position within each company's own list. Frequencies are never added across
  companies or turned into a probability. `learning/prep.py`.

Decisions and their reasons: [`project/DECISION_LOG.md`](project/DECISION_LOG.md).
