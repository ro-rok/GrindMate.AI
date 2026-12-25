# Running, testing, deploying, rolling back

## Requirements
Python 3.12, Node 22, MongoDB 8 (local or Atlas free tier). No paid service is required.

## Run locally
```bash
cd fastapi_backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
```
Copy `fastapi_backend/.env.example` to `fastapi_backend/.env` and replace the placeholder values (keep `APP_ENV=development`).
```bash
cd fastapi_backend && uvicorn app.main:app --reload --port 8000
```
```bash
cd frontend && npm run dev
```
Make yourself an admin after signing up:
```bash
cd fastapi_backend && python set_admin.py you@example.com
```

## Settings
All are listed with dummy values in [`fastapi_backend/.env.example`](../fastapi_backend/.env.example); defaults are in `app/config.py`.
Required in production: `MONGODB_URI`, `SECRET_KEY`, `ENCRYPTION_KEY`, `FRONTEND_ORIGINS`,
`BACKEND_BASE_URL`, and `TRUSTED_PROXY_COUNT` (usually 1). The web build needs `VITE_API_URL`.

## Tests
The backend tests create and drop their own database. Never point them at real data.
```bash
cd fastapi_backend && MONGODB_TEST_URI=mongodb://127.0.0.1:27017 python -m pytest -q
```
```bash
cd frontend && node --test
```
`node --test` rebuilds `dist/`. Set `VITE_API_URL` first if you need another backend address in it.

End-to-end journeys drive an installed Chrome against the real app on a throwaway database, with invented data
and a stand-in model. Name the backend's Python if `python3` lacks its packages:
```bash
cd frontend && PYTHON=/path/to/venv/bin/python npm run e2e
```
It rebuilds `dist/` for its own API address, so build again before deploying by hand. To try the screens
yourself on the same invented data: `cd fastapi_backend && python -m scripts.demo_server`.

## CI
`.github/workflows/app-ci.yml`: backend tests against MongoDB 8, lint, dependency audit, web build and tests,
database-export check and secret scan. It runs on pull requests and on pushes to `master` or `main`.
**It has not run on GitHub yet.** `ci.yml` belongs to the older Rails app.

## Deploying
In order:

1. Back up the database and check the backup restores.
2. Set the environment variables.
3. See what the migration would change (writes nothing):
   ```bash
   cd fastapi_backend && python -m app.catalog.migrate
   ```
4. Apply it:
   ```bash
   cd fastapi_backend && python -m app.catalog.migrate --apply
   ```
5. Deploy the backend (start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`). Check `/health`.
6. Deploy the web app (Vercel root `frontend`).
7. Check: sign up, sign in, open a problem, save a draft, open level 1, delete the test account.

Indexes are created at start-up. `python -m scripts.create_indexes` creates them by hand.

Deploy the backend before the web app: the new pages call routes the old backend does not have. Signed-in
users may need to sign in again.

## Rolling back
- **Web app:** redeploy the previous build. `leetcode-tracker-frontend` has not been tried against the new backend.
- **Backend:** redeploy the previous commit. The old `questions` collection is still there.
- **Migration:** `python -m app.catalog.migrate --rollback` restores every merged or re-pointed learner record from
  `migration_archive`. Roll back later imports first. Work recorded after the migration under new ids is not
  moved back, so decide quickly or restore the backup.
- **One import:** Admin, Catalog, "Roll back".

The migration has only been run on synthetic data. Rehearse on a copy of production first.
