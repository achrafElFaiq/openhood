import httpx

FORECAST_URL = "http://weather.test/forecast"


def parse_forecast(response: httpx.Response) -> list[float]:
    return [day["temperature"] for day in response.json()["days"]]


def forecast(city: str) -> list[float]:
    return parse_forecast(httpx.get(FORECAST_URL, params={"city": city}))


def forecasts(cities: list[str]) -> dict[str, list[float]]:
    with httpx.Client(timeout=5) as http:
        return {city: parse_forecast(http.get(FORECAST_URL, params={"city": city})) for city in cities}


async def radar_image(city: str):
    async with httpx.AsyncClient() as http:
        async with http.stream("GET", f"http://weather.test/radar/{city}.png") as response:
            async for block in response.aiter_bytes():
                yield block


def forecast_link(city: str) -> str:
    return str(httpx.URL(FORECAST_URL).copy_merge_params({"city": city}))
