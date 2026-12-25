# Test results

Run on 2026-12-24, macOS, Python 3.12, Node 22, MongoDB 8.0 on localhost, synthetic data.

## Baseline (commit 8439780)
| Run | Result |
|---|---|
| `test_api_regressions.py` (in-memory database) | 31 passed |
| `test_rate_limit_service.py` | 7 passed |
| New tests for the four reported bugs, run against the baseline | 6 failed |
| `pip-audit` | 5 pymongo and 14 starlette advisories |

The test set has since been reorganised, so the counts are not comparable one to one.

## Now
| Run | Result |
|---|---|
| `python -m pytest -q` | 134 passed, 1 warning |
| `node --test` (frontend) | 12 passed |
| `ruff check --select F app tests scripts set_admin.py` | passed |
| `pip-audit -r requirements.txt` | no known vulnerabilities |
| `gitleaks` on each staged commit | no leaks |
| Mock evaluation, 352 cases | level kept 1.00, injection 1.00, grounded 0.938 (stand-in, not a model) |
| Live Groq check, about 85 calls, roughly 50,000 tokens | see [`../EVALUATION.md`](../EVALUATION.md) |

## Browser pass (manual, local, stand-in model)
Exercised: sign up and in; dashboard; workspace with autosave, level 1 hint, hint report, tutor chat,
finishing an attempt, review page; plan; comparison; pattern challenge; explain-back; a full timed interview
with replay and retrospective; mistakes, suggestions, flashcard creation; progress, analytics, history,
settings; admin upload, preview, approve, rollback, hint reports, model comparison; the draft conflict dialog;
content security policy; 375 px width; light and dark.

Found and fixed during the pass: interview result defaulted to "Accepted"; a button pointed at a removed
route; an empty suggestions panel; rollback offered on imports that could not be rolled back; a password
reset form without a safe submit method.

Not exercised: saving a provider key, changing model, submitting the constraint and edge-case forms,
reviewing a flashcard, password recovery, account deletion and progress reset from the screen (all covered or
partly covered by API tests), keyboard-only and screen-reader use, real phones, Safari and Firefox.

## End-to-end journeys (2026-12-25)
`npm run e2e`: 15 of 15 passed, last run after mistake search, mistake editing and card editing were added. The
test ports can be changed with `E2E_API_PORT` and `E2E_WEB_PORT`; the runner stops if one is already in use.
Earlier it had passed twice in a row. Headless Chrome, invented data, stand-in model. Covers sign up,
data date and new marks, drafts, the six help levels and a refused skip, tutor, sync conflict, finishing,
flashcards and mistakes, practice forms, timed interview, settings and own key, 12 screens at 375 px with every
control named, keyboard focus and a dialog, admin import and catalog, password reset, progress reset, account
deletion. It closes most of the "not exercised" list above; a flashcard, password recovery and account deletion
are now driven from the screen.

## Dataset update pass
See `../DATASET_VALIDATION_RESULTS.md`.

## Not run
Live OpenAI or Anthropic calls, or a saved provider key. GitHub Actions. Load tests (the dataset paths were only timed locally, see `../DATASET_VALIDATION_RESULTS.md`). Anything against production.
