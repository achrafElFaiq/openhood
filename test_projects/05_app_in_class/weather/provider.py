import aiohttp


class ProviderError(RuntimeError):
    def __init__(self, station: str, status: int):
        super().__init__(f"provider answered {status} for {station}")
        self.status = status


class ForecastProvider:
    base_url = "https://forecast.test/v1"

    def describe(self) -> str:
        return self.base_url.split("/")[2]

    async def hourly(self, station: str, days: int) -> list[float]:
        payload = await self._request(f"/stations/{station}", {"days": days})
        return [float(h["temperature"]) for h in payload.get("hours", [])]

    async def _request(self, path: str, params: dict) -> dict:
        async with aiohttp.ClientSession() as session:
            async with session.get(self.base_url + path, params=params) as response:
                if response.status != 200:
                    raise ProviderError(path, response.status)
                return await response.json()
