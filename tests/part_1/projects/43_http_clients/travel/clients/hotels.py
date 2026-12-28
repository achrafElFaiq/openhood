import requests
from requests.adapters import HTTPAdapter

session = requests.Session()
session.headers.update({"Accept": "application/json"})
session.mount("http://", HTTPAdapter(max_retries=3))


def search(city: str) -> list[dict]:
    response = session.get("http://hotels.test/search", params={"city": city}, timeout=5)
    response.raise_for_status()
    return response.json()


def booking_request(hotel_id: str, nights: int) -> requests.PreparedRequest:
    request = requests.Request("POST", "http://hotels.test/bookings", json={"hotel": hotel_id, "nights": nights})
    return session.prepare_request(request)


def book(hotel_id: str, nights: int) -> str:
    response = session.send(booking_request(hotel_id, nights), timeout=5)
    return response.json()["confirmation"]
