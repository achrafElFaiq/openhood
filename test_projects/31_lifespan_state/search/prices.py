import httpx


class PriceClient:
    def __init__(self, http: httpx.AsyncClient):
        self.http = http

    async def current(self, sku: str) -> float:
        response = await self.http.get(f"/prices/{sku}")
        return self._amount(response.json())

    @staticmethod
    def _amount(body: dict) -> float:
        return body.get("cents", 0) / 100
