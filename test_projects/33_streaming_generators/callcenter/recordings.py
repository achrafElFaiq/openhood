from contextlib import asynccontextmanager

import httpx

BASE = "http://recordings.test"


@asynccontextmanager
async def client():
    async with httpx.AsyncClient(base_url=BASE, timeout=30) as http:
        yield http


def path(call_id: str) -> str:
    return f"/calls/{call_id}.wav"


async def probe(call_id: str) -> int:
    async with client() as http:
        response = await http.head(path(call_id))
    return int(response.headers.get("content-length", 0))


async def audio_chunks(call_id: str):
    async with client() as http, http.stream("GET", path(call_id)) as response:
        async for chunk in response.aiter_bytes():
            yield chunk
