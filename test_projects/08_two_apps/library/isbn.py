import httpx


async def lookup(isbn: str) -> dict:
    async with httpx.AsyncClient(base_url="https://books.test") as client:
        response = await client.get(f"/isbn/{isbn}.json")
    response.raise_for_status()
    return response.json()
