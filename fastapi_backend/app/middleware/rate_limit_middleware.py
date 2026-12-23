"""
Coarse per-address request limit, held in memory. Account and model quotas are kept in MongoDB
(services/throttle.py and llm/quota.py) so they survive restarts and several workers.
"""
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from ..core.security import client_ip


class RateLimitMiddleware(BaseHTTPMiddleware):
    hits: dict[str, list[float]] = {}
    WINDOW = 60
    MAX_REQUESTS = 240
    AUTH_MAX_REQUESTS = 10  # password and security-answer guesses, counted apart
    AUTH_PATHS = ("/users/sign_in", "/auth/forget-password")

    async def dispatch(self, request, call_next):
        if request.method == "OPTIONS":
            return await call_next(request)
        now = time.time()
        guessing = request.url.path.startswith(self.AUTH_PATHS)
        key = ("auth:" if guessing else "") + client_ip(request)
        recent = [t for t in self.hits.get(key, []) if now - t < self.WINDOW]
        if len(recent) >= (self.AUTH_MAX_REQUESTS if guessing else self.MAX_REQUESTS):
            self.hits[key] = recent
            return JSONResponse({"detail": "Too many requests. Wait a minute and try again."}, status_code=429, headers={"Retry-After": str(self.WINDOW)})
        recent.append(now)
        self.hits[key] = recent
        if len(self.hits) > 10_000:
            for k in [k for k, v in self.hits.items() if not v or now - v[-1] > self.WINDOW]:
                del self.hits[k]
        return await call_next(request)
