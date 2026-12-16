import httpx

_rates: dict[str, float] = {}


async def fetch_rate(country: str) -> float:
    async with httpx.AsyncClient() as client:
        reply = await client.get("https://vat.test/rates", params={"country": country})
        return reply.json()["standard"]


async def add_tax(amount: float, country: str) -> float:
    rate = _rates.get(country)
    if rate is None:
        rate = _rates[country] = await fetch_rate(country)
    return round(amount * (1 + rate), 2)
