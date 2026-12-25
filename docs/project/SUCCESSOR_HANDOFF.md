# Handoff

## State
Branch `upgrade/production-hardening` from `843978005ddd89dd41efe85fc2f041ee75808d23`, local commits only.
Nothing pushed or deployed. No production data touched. Start with `FEATURE_STATUS_MATRIX.md`.

## Commands
See `../OPERATIONS.md`. A backend test run needs a local MongoDB.

## Rules that must not be broken
- One tutor path (`app/tutor/pipeline.py`); nothing calls a provider around it for learner help.
- No silent change of model, provider or payer.
- A new collection with `user_id` goes into `app/services/account.py` and gets an index in `app/init_db.py`.
- Catalog changes go through `catalog/imports.py` so they can be rolled back.
- No company data, dumps or keys in Git.
- No source in `DATASET_SOURCES` gets a permission note unless someone actually gave it.

## Next, in order
1. Settings and accounts that only the owner can change.
2. A human reading of the live replies and a wider run; adjust prompts and `validate.py`.
3. Rehearse the migration on a copy of production, then deploy.
4. Automated browser tests for: sign in, hint levels, sync conflict, interview, admin import.
5. Keyboard and screen-reader audit.
6. Remove legacy code once the new app has run for a while.
