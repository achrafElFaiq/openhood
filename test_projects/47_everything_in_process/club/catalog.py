import httpx

RATINGS = {"Harbour": 7.9, "Lantern": 8.3}


def serve_rating(request: httpx.Request) -> httpx.Response:
    title = request.url.params["title"]
    return httpx.Response(200, json={"title": title, "rating": RATINGS.get(title)})


client = httpx.Client(base_url="http://ratings.test", transport=httpx.MockTransport(serve_rating))


def rating(title: str) -> float | None:
    return client.get("/ratings", params={"title": title}).json()["rating"]
