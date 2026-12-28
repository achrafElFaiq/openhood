from library.isbn import lookup

BOOKS: dict[str, dict] = {
    "9780141439518": {"title": "Pride and Prejudice", "copies": 3},
}


async def describe(isbn: str) -> dict | None:
    book = BOOKS.get(isbn)
    if book is None:
        return None
    if "author" not in book:
        book["author"] = (await lookup(isbn)).get("author")
    return book


def search(text: str) -> list[dict]:
    return [{"isbn": k, **b} for k, b in BOOKS.items() if text.lower() in b["title"].lower()]


async def register(isbn: str, copies: int) -> dict:
    details = await lookup(isbn)
    BOOKS[isbn] = {"title": details["title"], "author": details.get("author"), "copies": copies}
    return BOOKS[isbn]


def remove(isbn: str) -> bool:
    return BOOKS.pop(isbn, None) is not None
