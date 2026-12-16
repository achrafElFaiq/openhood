import time
from collections import defaultdict

from fastapi import HTTPException, Request


class RateLimiter:
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.hits: dict[str, list[float]] = defaultdict(list)

    def __call__(self, request: Request) -> None:
        client = request.client.host if request.client else "unknown"
        recent = self._recent(client)
        if len(recent) >= self.per_minute:
            raise HTTPException(429, "slow down")
        recent.append(time.time())

    def _recent(self, client: str) -> list[float]:
        cutoff = time.time() - 60
        self.hits[client] = [hit for hit in self.hits[client] if hit > cutoff]
        return self.hits[client]
