import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .catalog.migrate import needs_migration
from .config import get_settings
from .core.errors import register_error_handlers
from .db import get_database
from .init_db import create_indexes
from .middleware import CSRFMiddleware, RateLimitMiddleware, SecurityHeadersMiddleware
from .routers import admin, analytics, auth, companies, patterns, ping, questions, timer, tutor, users, workspace, prep, practice, interview, quality

logger = logging.getLogger("grindmate")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = get_database()
    await create_indexes(db)
    if await needs_migration(db):
        logger.critical("Questions from before the catalog change have not been migrated, so company lists will look "
                        "empty. Run: python -m app.catalog.migrate (dry run), then with --apply.")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    problems = settings.startup_problems()
    if problems and settings.is_production:
        # Refusing to start beats signing sessions with a key anyone can read in the repository.
        raise RuntimeError("Unsafe configuration: " + "; ".join(problems))
    for problem in problems:
        logger.warning("Configuration: %s", problem)

    docs = None if settings.is_production else "/docs"
    app = FastAPI(title="GrindMate API", lifespan=lifespan, docs_url=docs, redoc_url=None,
                  openapi_url=None if settings.is_production else "/openapi.json")

    # The last one added runs first. CORS stays outermost so that refusals are readable by the web app.
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(CSRFMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=settings.frontend_origins_list, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"], allow_headers=["*"],
                       expose_headers=["Retry-After"])
    register_error_handlers(app)

    # tutor before questions: /questions/rate-budget must not be read as a question called "rate-budget"
    for module in (ping, auth, users, companies, tutor, questions, timer, patterns, admin, analytics, workspace, prep, practice, interview, quality):
        app.include_router(module.router)

    @app.get("/")
    def root():
        return {"name": "GrindMate API", "status": "running", "health": "/health"}

    @app.get("/health")
    async def health(db=Depends(get_database)):
        await db.command("ping")
        return {"status": "ok", "catalog_needs_migration": await needs_migration(db)}

    return app


app = create_app()
