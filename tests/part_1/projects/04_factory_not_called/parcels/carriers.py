import requests

CARRIERS = {
    "DH": "https://api.dhl.test/track",
    "UP": "https://api.ups.test/shipments",
}


class UnknownCarrier(ValueError):
    pass


def carrier_url(number: str) -> str:
    url = CARRIERS.get(number[:2].upper())
    if url is None:
        raise UnknownCarrier(number)
    return url


def normalise(payload: dict) -> dict:
    return {"state": payload.get("status", "unknown").lower(), "city": payload.get("city")}


def fetch_status(number: str) -> dict:
    response = requests.get(carrier_url(number), params={"number": number}, timeout=10)
    response.raise_for_status()
    return normalise(response.json())
