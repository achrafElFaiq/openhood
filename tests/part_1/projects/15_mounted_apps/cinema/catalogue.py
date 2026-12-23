import requests

CATALOGUE_URL = "https://movies.test/api"


def now_showing(city: str) -> list[dict]:
    listing = _get("/showings", city=city)
    return [entry["movie"] for entry in listing]


def find_movie(movie_id: int) -> dict:
    return _get(f"/movies/{movie_id}")


def _get(path: str, **params):
    response = requests.get(CATALOGUE_URL + path, params=params, timeout=3)
    response.raise_for_status()
    return response.json()
