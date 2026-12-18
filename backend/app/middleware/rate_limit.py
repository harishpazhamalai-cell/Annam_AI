import time
from collections import defaultdict, deque
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class SimpleRateLimitMiddleware(BaseHTTPMiddleware):
    """Lightweight sliding-window rate limiter for auth and AI endpoints."""

    def __init__(self, app, limits: dict[str, tuple[int, int]] | None = None) -> None:
        super().__init__(app)
        self.limits = limits or {
            "/api/auth/login": (20, 60),
            "/api/auth/register": (15, 60),
            "/api/auth/forgot-password": (10, 60),
            "/api/ai/classify-image": (30, 60),
        }
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        rule = self.limits.get(path)
        if rule is None:
            return await call_next(request)

        max_calls, window_sec = rule
        client_ip = request.client.host if request.client else "unknown"
        key = f"{client_ip}:{path}"
        now = time.monotonic()
        bucket = self._hits[key]
        while bucket and now - bucket[0] > window_sec:
            bucket.popleft()

        if len(bucket) >= max_calls:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please wait a moment and try again."},
            )
        bucket.append(now)
        return await call_next(request)
