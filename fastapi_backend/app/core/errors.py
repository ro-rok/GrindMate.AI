"""Errors a client may see. Anything unexpected becomes a generic 500 with a request id."""
import logging
import uuid

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger("grindmate")


class AppError(Exception):
    def __init__(self, status: int, message: str, *, code: str = "", headers: dict | None = None, extra: dict | None = None):
        super().__init__(message)
        self.status, self.message, self.code = status, message, code
        self.headers, self.extra = headers, extra or {}


def oid(value: str, what: str = "id") -> ObjectId:
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError):
        raise AppError(400, f"Invalid {what}", code="invalid_id")


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError):
        body = {"detail": exc.message, **exc.extra}
        if exc.code:
            body["code"] = exc.code
        return JSONResponse(body, status_code=exc.status, headers=exc.headers)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        request_id = uuid.uuid4().hex[:12]
        # The type and place are enough to debug; messages can carry private values.
        logger.error("unhandled %s on %s %s [%s]", type(exc).__name__, request.method, request.url.path, request_id, exc_info=exc)
        return JSONResponse({"detail": "Something went wrong on the server.", "request_id": request_id}, status_code=500)
