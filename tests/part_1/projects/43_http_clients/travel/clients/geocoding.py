import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import aiohttp


async def locate(city: str) -> tuple[float, float]:
    async with aiohttp.ClientSession() as session:
        async with session.get("http://geo.test/search", params={"q": city}) as response:
            found = await response.json()
    return found["lat"], found["lon"]


def _lookup_request(city: str) -> Request:
    return Request("http://countries.test/lookup?" + urlencode({"city": city}), headers={"Accept": "application/json"})


def country_of(city: str) -> str:
    with urlopen(_lookup_request(city), timeout=5) as response:
        return json.load(response)["country"]
