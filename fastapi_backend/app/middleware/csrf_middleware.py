"""
CSRF protection for state-changing requests, in two layers.

1. Origin: a browser names the page that sent the request. Only our own pages may send changes,
   which also covers sign-in and refresh, where there is no token yet.
2. Double-submit token: with a session cookie, the X-CSRF-Token header must match the csrf cookie.
"""
import logging
import secrets

from fastapi import Request, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from ..config import get_settings

logger = logging.getLogger("grindmate")


class CSRFMiddleware(BaseHTTPMiddleware):
    PROTECTED_METHODS = {"POST", "PUT", "DELETE", "PATCH"}
    # No token yet (or the token is what is being renewed). The Origin check still applies.
    TOKEN_EXEMPT_PATHS = {
        "/users", "/users.json", "/users/sign_in", "/users/sign_in.json", "/users/sign_out", "/users/sign_out.json",
        "/auth/refresh",
        "/auth/forget-password/initiate", "/auth/forget-password/initiate.json",
        "/auth/forget-password/verify", "/auth/forget-password/verify.json",
    }

    async def dispatch(self, request: Request, call_next):
        if request.method not in self.PROTECTED_METHODS:
            return await call_next(request)
        settings = get_settings()

        origin = request.headers.get("origin")
        if origin and origin.rstrip("/") not in settings.frontend_origins_list and origin != str(request.base_url).rstrip("/"):
            return self._refuse(request, "CSRF origin not allowed")

        if request.url.path not in self.TOKEN_EXEMPT_PATHS:
            header = request.headers.get("X-CSRF-Token")
            cookie = request.cookies.get(settings.csrf_token_cookie_name)
            has_session = settings.access_token_cookie_name in request.cookies
            if not header:
                return self._refuse(request, "CSRF token missing")
            if (cookie or has_session) and (not cookie or not secrets.compare_digest(header.encode(), cookie.encode())):
                return self._refuse(request, "CSRF token mismatch")

        return await call_next(request)

    @staticmethod
    def _refuse(request: Request, reason: str) -> JSONResponse:
        # Returned, not raised: an exception raised in a middleware reaches the client as a 500.
        logger.warning("%s: %s %s", reason, request.method, request.url.path)
        return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"detail": reason})
