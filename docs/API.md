# API

Run the backend and open `/docs` for request and response shapes. Errors are `{"detail": ..., "code": ...}`.
Sessions are cookies; changes need the `X-CSRF-Token` header and an allowed `Origin`. Older `.json` aliases are not listed.

## Service
| Method | Path |
|---|---|
| GET | `/ping` |
| GET | `/` |
| GET | `/health` |

## Accounts
| Method | Path |
|---|---|
| POST | `/users` |
| POST | `/users/sign_in` |
| POST | `/auth/refresh` |
| GET | `/csrf-token` |
| DELETE | `/users/sign_out` |
| GET | `/users/current` |
| GET | `/auth/security-questions` |
| POST | `/auth/forget-password/initiate` |
| POST | `/auth/forget-password/verify` |
| GET | `/users/me/streak` |
| GET | `/users/me/analytics` |
| POST | `/users/reset_progress` |
| GET | `/users/me/llm` |
| PUT, DELETE | `/users/me/llm/keys/{provider}` |
| PUT | `/users/me/llm/preferences` |
| POST, DELETE | `/users/me/byok` |
| GET | `/users/me/byok/status` |
| DELETE, PATCH | `/users/me` |

## Catalog
| Method | Path |
|---|---|
| GET | `/companies` |
| GET | `/catalog/status` |
| GET | `/companies/{company_identifier}` |
| GET | `/companies/{company_identifier}/topics` |
| GET | `/companies/{company_identifier}/questions` |
| GET | `/companies/{company_identifier}/questions/random` |
| POST, DELETE | `/companies/{company_identifier}/questions/{question_ref}/solve` |
| GET | `/patterns/` |
| POST | `/patterns/derive` |
| POST | `/patterns/reload` |

## Tutor
| Method | Path |
|---|---|
| GET | `/questions/rate-budget` |
| POST | `/tutor/chat` |
| POST | `/tutor/session/initialize` |
| POST | `/tutor/session/update` |
| POST | `/tutor/session/end` |
| GET | `/tutor/sessions` |
| POST | `/tutor/reset` |

## Learner work
| Method | Path |
|---|---|
| GET | `/questions/{question_ref}/hints` |
| POST | `/questions/{question_ref}/hints/{level}/unlock` |
| POST | `/questions/{question_ref}/chat` |
| GET | `/questions/random/smart` |
| GET | `/questions/{question_ref}` |
| GET | `/questions/{question_ref}/leetcode-content` |
| POST, DELETE | `/questions/{question_ref}/solve` |
| POST | `/timer/start` |
| POST | `/timer/stop` |
| POST | `/timer/reset` |
| GET | `/timer/{question_id}/state` |
| GET | `/analytics/user/recent-solved-companies` |
| GET, PUT, DELETE | `/questions/{question_ref}/workspace` |
| GET, POST | `/questions/{question_ref}/snapshots` |
| DELETE | `/snapshots/{snapshot_id}` |
| GET | `/snapshots/compare` |
| POST | `/questions/{question_ref}/attempts/finish` |
| GET | `/questions/{question_ref}/timeline` |
| POST | `/questions/{question_ref}/challenges/constraint` |
| GET, POST | `/questions/{question_ref}/edge-cases` |
| POST | `/questions/{question_ref}/edge-cases/suggest` |
| GET, POST | `/questions/{question_ref}/explanations` |
| POST | `/questions/{question_ref}/mistakes/suggest` |
| POST | `/questions/{question_ref}/hints/{level}/feedback` |

## Admin
| Method | Path |
|---|---|
| GET | `/api/admin/catalog/status` |
| GET | `/api/admin/catalog/sources` |
| POST | `/api/admin/catalog/sources/{source_id}/check` |
| GET | `/api/admin/catalog/imports/{older}/compare/{newer}` |
| GET, POST | `/api/admin/catalog/imports` |
| POST | `/api/admin/catalog/fetch-source` |
| GET | `/api/admin/catalog/imports/{import_id}` |
| POST | `/api/admin/catalog/imports/{import_id}/{action}` |
| POST | `/api/admin/import/graphql-dump/{step}` |
| POST | `/api/admin/import/graphql-dump/company-{step}` |
| POST | `/api/admin/companies/{company_id}/refresh` |
| POST | `/api/admin/companies/populate-all` |
| GET | `/api/admin/questions` |
| PATCH | `/api/admin/questions/{problem_ref}` |
| POST | `/api/admin/questions/{problem_ref}/mark-removed` |
| POST | `/api/admin/questions/{problem_ref}/unremove` |
| POST | `/api/admin/migrate/slugs` |
| GET | `/api/admin/audit-logs` |
| GET | `/analytics/admin/dashboard` |
| GET | `/api/admin/feedback` |
| PATCH | `/api/admin/feedback/{feedback_id}` |
| GET | `/api/admin/evals/benchmark` |
| POST | `/api/admin/evals/compare` |

## Planning and review
| Method | Path |
|---|---|
| GET | `/prep/companies` |
| GET, POST | `/prep/queue` |
| POST | `/prep/queue/{question_id}` |
| GET | `/review` |
| POST | `/review/{question_ref}/postpone` |
| GET | `/learning/map` |
| GET | `/learning/paths` |
| GET | `/learning/nodes/{node_id}/problems` |
| GET | `/reports/preparation` |

## Practice and memory
| Method | Path |
|---|---|
| POST | `/practice/pattern-challenges` |
| POST | `/practice/pattern-challenges/{challenge_id}/answer` |
| POST | `/practice/constraints/{challenge_id}/answer` |
| PATCH, DELETE | `/practice/edge-cases/{case_id}` |
| GET | `/memory/observations` |
| PATCH | `/memory/observations/{observation_id}` |
| GET, POST | `/memory/mistakes` |
| PATCH, DELETE | `/memory/mistakes/{mistake_id}` |
| GET, POST | `/memory/flashcards` |
| POST | `/memory/mistakes/{mistake_id}/flashcard` |
| PATCH, DELETE | `/memory/flashcards/{card_id}` |
| POST | `/memory/flashcards/{card_id}/review` |

## Interview
| Method | Path |
|---|---|
| GET, POST | `/interviews` |
| GET | `/interviews/{interview_id}` |
| POST | `/interviews/{interview_id}/advance` |
| POST | `/interviews/{interview_id}/pause` |
| POST | `/interviews/{interview_id}/resume` |
| POST | `/interviews/{interview_id}/messages` |
| POST | `/interviews/{interview_id}/finish` |
| GET | `/interviews/{interview_id}/replay` |
| POST | `/interviews/{interview_id}/retrospective` |
