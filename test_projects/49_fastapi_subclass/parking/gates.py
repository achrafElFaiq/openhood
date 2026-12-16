import httpx


class GateClient:
    def __init__(self, base_url: str):
        self.base_url = base_url

    async def open(self, gate: str) -> bool:
        async with httpx.AsyncClient(base_url=self.base_url, timeout=3) as client:
            response = await client.post(f"/gates/{gate}/open")
        return response.status_code == 200
