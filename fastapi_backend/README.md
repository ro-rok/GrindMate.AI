# GrindMate API

FastAPI and MongoDB.

```bash
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

Interactive docs are at `/docs` outside production.

- Setup, tests, migration, deployment: [`../docs/OPERATIONS.md`](../docs/OPERATIONS.md)
- Modules and data: [`../docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md)
- Routes: [`../docs/API.md`](../docs/API.md)

| Command | Does |
|---|---|
| `python -m app.catalog.migrate [--apply \| --rollback]` | Move to one record per problem |
| `python set_admin.py <email> [--remove]` | Grant or remove admin |
| `python -m app.evals.run --provider mock` | Run the tutor benchmark |
| `python -m scripts.create_indexes` | Create indexes by hand |
