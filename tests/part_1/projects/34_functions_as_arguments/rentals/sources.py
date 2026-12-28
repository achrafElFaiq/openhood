import logging

import httpx

log = logging.getLogger(__name__)


async def fetch_reviews(listing_id: int, limit: int) -> list[dict]:
    async with httpx.AsyncClient() as client:
        response = await client.get("http://reviews.test/reviews", params={"listing": listing_id, "limit": limit})
    return response.json()


class SupplierClient:
    def __init__(self, supplier: str):
        self.supplier = supplier
        self.failures = 0

    async def listings(self) -> list[dict]:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"http://suppliers.test/{self.supplier}/listings")
        return response.json()

    def report(self, error: Exception) -> None:
        self.failures += 1
        log.warning("%s failed %d times: %s", self.supplier, self.failures, error)
