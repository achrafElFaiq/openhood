from .base import ApiClient


class TrainsClient(ApiClient):
    base_url = "http://trains.test"

    async def get(self, path: str, **params) -> dict:
        params.setdefault("currency", "EUR")
        return await super().get(path, **params)

    async def timetable(self, station: str) -> list[dict]:
        return (await self.get(f"/stations/{station}/departures"))["departures"]
