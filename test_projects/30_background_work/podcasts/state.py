import asyncio

jobs: dict[str, str] = {}
running: set[asyncio.Task] = set()


def mark(episode_id: str, status: str) -> None:
    jobs[episode_id] = status


def keep(task: asyncio.Task) -> asyncio.Task:
    running.add(task)
    task.add_done_callback(forget)
    return task


def forget(task: asyncio.Task) -> None:
    running.discard(task)
