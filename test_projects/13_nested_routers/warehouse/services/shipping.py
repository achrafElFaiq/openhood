import httpx

CARRIER_URL = "https://carriers.test/v2"


async def pickups(carrier: str):
    async with httpx.AsyncClient(base_url=CARRIER_URL, timeout=5) as client:
        response = await client.get(f"/{carrier}/pickups")
    response.raise_for_status()
    return response.json()
