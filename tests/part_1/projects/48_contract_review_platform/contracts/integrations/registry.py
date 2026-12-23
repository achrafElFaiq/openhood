import httpx


class CompanyRegistry:
    def __init__(self, http: httpx.AsyncClient, base_url: str):
        self.http = http
        self.base_url = base_url

    async def status(self, company: str) -> str:
        response = await self.http.get(f"{self.base_url}/companies", params={"name": company})
        return response.json().get("status", "unknown")
