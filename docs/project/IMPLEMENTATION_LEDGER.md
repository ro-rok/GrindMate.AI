# Implementation ledger

Branch `upgrade/production-hardening`, from baseline `843978005ddd89dd41efe85fc2f041ee75808d23`.
Nothing has been pushed or deployed, and no production data has been touched.

## How to run the backend tests
A local MongoDB is needed (the tests create and drop their own database).

    cd fastapi_backend
    pip install -r requirements-dev.txt
    MONGODB_TEST_URI=mongodb://127.0.0.1:27017 python -m pytest -q

## Baseline
`tests/test_api_regressions.py` 31 passed (in-memory database); `tests/test_rate_limit_service.py` 7 passed (local MongoDB).

## Done
| Work | Verification |
|---|---|
| Security pass: admin only by database role, fail-closed production settings, Origin + token CSRF check, proxy-aware client address, refresh rotation with reuse detection, token version, throttled sign-in and recovery, account deletion across all learner collections, no provider or server error text to clients, upgraded dependencies (pip-audit clean), secret scan and ignore rules | `tests/test_security.py`, `tests/test_reported_bugs.py` |
| Four reported bugs: hint cache key, history order, level enforcement and problem grounding, hard-coded admin address | `tests/test_reported_bugs.py`: 6 failed at baseline, 6 pass now |
| Canonical catalog (one problem across companies), staged import with preview, approval and rollback, reversible migration of existing data | exercised by the API tests; dedicated import and migration tests pending |
| One tutor pipeline, provider layer (Groq, OpenAI, Anthropic), per-learner and shared quotas | API tests; adapter and quota tests pending |

## In progress / next
1. Import, rollback and migration tests; provider adapter and quota tests.
2. Saved drafts and notes, learning features, interview mode, evaluation.
3. Web app integration, browser verification, documentation, delivery package.
