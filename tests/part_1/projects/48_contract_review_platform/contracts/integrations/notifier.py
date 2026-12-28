import httpx
from tenacity import AsyncRetrying, stop_after_attempt


class Notifier:
    def __init__(self, http: httpx.AsyncClient):
        self.http = http

    async def send(self, url: str, event: dict) -> None:
        async for attempt in AsyncRetrying(stop=stop_after_attempt(3)):
            with attempt:
                response = await self.http.post(url, json=event)
                response.raise_for_status()
