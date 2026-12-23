from .base import ApiClient


class FlightsClient(ApiClient):
    base_url = "http://flights.test/v2"

    async def search(self, origin: str, destination: str) -> list[dict]:
        answer = await self.get("/offers", origin=origin, destination=destination)
        return answer["offers"]

    async def hold(self, offer_id: str) -> str:
        answer = await self.post("/holds", {"offer": offer_id})
        return answer["reference"]
