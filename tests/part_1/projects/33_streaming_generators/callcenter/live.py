import asyncio
from collections import deque

waiting_calls: deque[str] = deque()


class QueueTicker:
    def __init__(self, ticks: int):
        self.left = ticks

    def __aiter__(self):
        return self

    async def __anext__(self) -> int:
        if self.left == 0:
            raise StopAsyncIteration
        self.left -= 1
        await asyncio.sleep(1)
        return self.size()

    def size(self) -> int:
        return len(waiting_calls)
