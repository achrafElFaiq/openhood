import httpx

ARTICLES = {"Reset a password": "Use the link on the sign-in page.", "Export data": "Open Settings, then Export."}


def titles() -> list[str]:
    return list(ARTICLES)


def scan(text: str) -> str | None:
    words = set(text.lower().split())
    for title, body in ARTICLES.items():
        if words & set(title.lower().split()):
            return body
    return None


async def search(text: str) -> str | None:
    if local := scan(text):
        return local
    return await search_wiki(text)


async def search_wiki(text: str) -> str | None:
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get("http://wiki.test/search", params={"q": text})
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            return explain(error)
        except httpx.HTTPError:
            return None
    return response.json().get("summary")


def explain(error: httpx.HTTPStatusError) -> str | None:
    return "Too many searches, try again" if error.response.status_code == 429 else None
