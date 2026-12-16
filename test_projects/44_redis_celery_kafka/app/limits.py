from fastapi import HTTPException, Request

from app.cache import cache_key, count_hit


async def rate_limit(request: Request) -> None:
    hits = await count_hit(cache_key("hits", request.client.host))
    if hits > 100:
        raise HTTPException(429, "too many requests")
