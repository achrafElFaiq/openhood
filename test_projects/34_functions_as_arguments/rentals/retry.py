import asyncio
from collections.abc import Awaitable, Callable
from typing import Any


def ignore(error: Exception) -> None:
    return None


async def with_retry(
    operation: Callable[[], Awaitable[Any]],
    attempts: int = 3,
    on_error: Callable[[Exception], None] = ignore,
) -> Any:
    for attempt in range(1, attempts + 1):
        try:
            return await operation()
        except Exception as error:
            on_error(error)
            if attempt == attempts:
                raise
            await asyncio.sleep(attempt)
