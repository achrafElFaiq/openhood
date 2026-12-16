import json
import os

from redis import asyncio as aioredis


async def connect():
    redis = aioredis.from_url(os.getenv("REDIS_URL", "redis://cache:6379/0"))
    await redis.ping()
    return redis


class ResultCache:
    def __init__(self, redis, ttl: int = 60):
        self.redis = redis
        self.ttl = ttl

    async def get(self, query: str) -> list[str] | None:
        raw = await self.redis.get(f"q:{query}")
        return json.loads(raw) if raw else None

    async def put(self, query: str, hits: list[str]) -> None:
        await self.redis.set(f"q:{query}", json.dumps(hits), ex=self.ttl)

    async def close(self) -> None:
        await self.redis.aclose()
