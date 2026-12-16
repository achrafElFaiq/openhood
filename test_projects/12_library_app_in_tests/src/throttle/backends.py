import time


class MemoryBackend:
    def __init__(self):
        self._hits = {}

    async def incr(self, key: str, window: int) -> int:
        bucket = (key, int(time.time()) // window)
        self._hits[bucket] = self._hits.get(bucket, 0) + 1
        return self._hits[bucket]


class RedisBackend:
    def __init__(self, url: str):
        from redis.asyncio import Redis

        self._redis = Redis.from_url(url)

    async def incr(self, key: str, window: int) -> int:
        count = await self._redis.incr(key)
        if count == 1:
            await self._redis.expire(key, window)
        return count
