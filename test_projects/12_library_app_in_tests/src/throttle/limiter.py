from fastapi import HTTPException, Request


def client_key(request: Request) -> str:
    return request.headers.get("x-forwarded-for") or (request.client.host if request.client else "unknown")


class RateLimit:
    """Use as a dependency: ``Depends(RateLimit(10, backend=MemoryBackend()))``."""

    def __init__(self, limit: int, window: int = 60, *, backend):
        self.limit = limit
        self.window = window
        self.backend = backend

    async def __call__(self, request: Request) -> None:
        if await self.backend.incr(client_key(request), self.window) > self.limit:
            raise HTTPException(429, "Too many requests")
