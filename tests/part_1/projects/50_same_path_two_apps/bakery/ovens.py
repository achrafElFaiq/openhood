import httpx

OVENS_URL = "http://ovens.test"


def temperature(oven: int) -> float:
    response = httpx.get(f"{OVENS_URL}/{oven}", timeout=2)
    response.raise_for_status()
    return response.json()["celsius"]


def all_hot() -> bool:
    return all(temperature(oven) > 180 for oven in (1, 2))
