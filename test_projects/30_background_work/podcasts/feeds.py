import asyncio
from typing import Annotated

import aiohttp
from fastapi import APIRouter, BackgroundTasks, Depends, Query

router = APIRouter(prefix="/feeds")

last_seen: dict[str, int] = {}


async def fetch_feed(session: aiohttp.ClientSession, url: str) -> str:
    async with session.get(url) as response:
        return await response.text()


def count_items(xml: str) -> int:
    return xml.count("<item>")


async def refresh(url: str, session: aiohttp.ClientSession) -> int:
    last_seen[url] = count_items(await fetch_feed(session, url))
    return last_seen[url]


def trim_history() -> None:
    while len(last_seen) > 500:
        last_seen.pop(next(iter(last_seen)))


def schedule_trim(tasks: BackgroundTasks) -> None:
    tasks.add_task(trim_history)


@router.post("/refresh", dependencies=[Depends(schedule_trim)])
async def refresh_feeds(url: Annotated[list[str], Query()]):
    async with aiohttp.ClientSession() as session:
        tasks = [asyncio.ensure_future(refresh(one, session)) for one in url]
        done, pending = await asyncio.wait(tasks, timeout=20)
        for task in pending:
            task.cancel()
    return {"refreshed": len(done), "items": sum(task.result() for task in done)}
