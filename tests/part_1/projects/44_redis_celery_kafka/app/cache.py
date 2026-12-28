import functools
import json

from redis.asyncio import Redis

from app.config import REDIS_URL

redis = Redis.from_url(REDIS_URL, decode_responses=True)


def cache_key(prefix: str, *parts) -> str:
    return ":".join([prefix, *map(str, parts)])


def cached(prefix: str, ttl: int = 60):
    def decorator(fn):
        @functools.wraps(fn)
        async def wrapper(*args):
            key = cache_key(prefix, *args)
            stored = await redis.get(key)
            if stored is not None:
                return json.loads(stored)
            value = await fn(*args)
            await redis.set(key, json.dumps(value), ex=ttl)
            return value

        return wrapper

    return decorator


def queue_hit(pipe, key: str, window: int) -> None:
    pipe.incr(key)
    pipe.expire(key, window)


async def count_hit(key: str, window: int = 60) -> int:
    async with redis.pipeline(transaction=True) as pipe:
        queue_hit(pipe, key, window)
        hits, _ = await pipe.execute()
    return hits


async def forget(prefix: str) -> None:
    async for key in redis.scan_iter(match=f"{prefix}:*"):
        await redis.delete(key)
