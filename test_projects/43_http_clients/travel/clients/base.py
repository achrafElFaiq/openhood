import httpx


class UpstreamError(RuntimeError):
    pass


class ApiClient:
    base_url = "http://partners.test"

    def __init__(self, token: str, timeout: float = 10.0):
        self._http = httpx.AsyncClient(
            base_url=self.base_url, timeout=timeout, headers={"Authorization": f"Bearer {token}"}
        )

    async def get(self, path: str, **params) -> dict:
        return await self._request("GET", path, params=params)

    async def post(self, path: str, body: dict) -> dict:
        return await self._request("POST", path, json=body)

    async def _request(self, method: str, path: str, **options) -> dict:
        response = await self._http.request(method, path, **options)
        return self._decode(response)

    @staticmethod
    def _decode(response: httpx.Response) -> dict:
        if response.is_error:
            raise UpstreamError(f"{response.request.url} answered {response.status_code}")
        return response.json()
