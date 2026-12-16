from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from .limiter import client_key


class ThrottleMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, *, backend, limit: int, window: int = 60):
        super().__init__(app)
        self.backend = backend
        self.limit = limit
        self.window = window

    async def dispatch(self, request, call_next):
        if await self.backend.incr(client_key(request), self.window) > self.limit:
            return JSONResponse({"detail": "Too many requests"}, status_code=429)
        return await call_next(request)
