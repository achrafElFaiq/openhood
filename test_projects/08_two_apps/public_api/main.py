from fastapi import FastAPI, HTTPException

from library import catalog
from library.loans import NoCopyLeft, desk

app = FastAPI(title="City library")


@app.get("/books")
async def search_books(q: str = ""):
    return catalog.search(q)


@app.get("/books/{isbn}")
async def book_details(isbn: str):
    book = await catalog.describe(isbn)
    if book is None:
        raise HTTPException(404)
    return book


@app.post("/books/{isbn}/loans")
async def borrow_book(isbn: str, member: str):
    try:
        return {"left": desk.borrow(isbn, member)}
    except NoCopyLeft:
        raise HTTPException(409, "No copy left")
