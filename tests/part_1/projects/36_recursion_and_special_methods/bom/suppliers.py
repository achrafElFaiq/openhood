import requests

from bom.purchasing import MINIMUM


def best(ref: str) -> str:
    offers = requests.get("http://suppliers.test/offers", params={"ref": ref, "minimum": MINIMUM}, timeout=5).json()
    return offers[0]["supplier"] if offers else fallback()


def fallback() -> str:
    return "local workshop"
