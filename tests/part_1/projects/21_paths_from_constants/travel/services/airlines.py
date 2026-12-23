from datetime import date

import httpx

from travel.core.config import settings


class AirlineClient:
    def __init__(self):
        self.http = httpx.AsyncClient(base_url=settings.flights_url)

    async def search(self, origin: str, destination: str, day: date):
        return await self._get("/search", {"from": origin, "to": destination, "day": day.isoformat()})

    async def status(self, flight_number: str):
        return await self._get(f"/flights/{flight_number}")

    async def _get(self, path: str, params: dict | None = None):
        response = await self.http.get(path, params=params)
        response.raise_for_status()
        return response.json()
