"""
CSRF protection middleware using double-submit cookie pattern.

The CSRF token is stored in both:
1. A non-HttpOnly cookie (csrf_token) - can be read by JavaScript
2. Response body on login/register - frontend stores this and sends in X-CSRF-Token header

For state-changing requests (POST, PUT, DELETE, PATCH), the middleware validates
that the X-CSRF-Token header matches the csrf_token cookie.
"""
import logging
import secrets

from fastapi import Request, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from ..config import get_settings

logger = logging.getLogger("uvicorn")


class CSRFMiddleware(BaseHTTPMiddleware):
    """
    Middleware to validate CSRF tokens on state-changing requests.
    """
    
    # Methods that require CSRF protection
    PROTECTED_METHODS = {"POST", "PUT", "DELETE", "PATCH"}
    
    # Paths that don't require CSRF protection (login, register, public endpoints)
    EXEMPT_PATHS = {
        "/users",
        "/users.json",
        "/users/sign_in",
        "/users/sign_in.json",
        "/users/sign_out",
        "/users/sign_out.json",
        "/auth/refresh",  # Refresh endpoint uses refresh token cookie, not CSRF
        "/auth/forget-password/initiate",
        "/auth/forget-password/initiate.json",
        "/auth/forget-password/verify",
        "/auth/forget-password/verify.json",
        "/docs",
        "/openapi.json",
        "/redoc",
        "/ping",
    }
    
    # Path prefixes that don't require CSRF protection
    EXEMPT_PREFIXES = set()  # Empty - all endpoints require CSRF unless explicitly listed above
    
    async def dispatch(self, request: Request, call_next):
        """
        Validate CSRF token for protected requests.
        """
        # Skip CSRF check for safe methods (GET, HEAD, OPTIONS)
        if request.method not in self.PROTECTED_METHODS:
            return await call_next(request)
        
        # Skip CSRF check for exempt paths
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)
        
        # Skip CSRF check for exempt path prefixes
        for prefix in self.EXEMPT_PREFIXES:
            if request.url.path.startswith(prefix):
                return await call_next(request)
        
        # Get CSRF token from header
        csrf_header = request.headers.get("X-CSRF-Token")
        
        # Get CSRF token from cookie
        settings = get_settings()
        csrf_cookie = request.cookies.get(settings.csrf_token_cookie_name)
        
        # A request with no session cookie has no login to abuse, so only the header is required.
        # With a session, the header must match the cookie: another site can make the browser
        # send the cookies, but it cannot read the token to put in the header.
        has_session = settings.access_token_cookie_name in request.cookies
        if not csrf_header:
            return self._refuse(request, "CSRF token missing")
        if csrf_cookie or has_session:
            if not csrf_cookie or not secrets.compare_digest(csrf_header.encode(), csrf_cookie.encode()):
                return self._refuse(request, "CSRF token mismatch")
        
        # Token is valid, proceed with request
        return await call_next(request)
    
    @staticmethod
    def _refuse(request: Request, reason: str) -> JSONResponse:
        # Returned, not raised: an HTTPException raised in a middleware reaches the client as a 500.
        # Never log the token itself.
        logger.warning(f"{reason}: {request.method} {request.url.path}")
        return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"detail": reason})
