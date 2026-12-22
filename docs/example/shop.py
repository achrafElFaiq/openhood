"""A small bookshop API, used in the documentation of openhood."""
import os
import sqlite3
from contextlib import closing

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from openhood import openhood

DB = os.environ.get("SHOP_DB", "shop.db")
PAYMENTS = os.environ.get("PAYMENTS_URL", "http://127.0.0.1:8001")
PAYMENTS_KEY = "example-key-not-real"

app = FastAPI(title="Bookshop", openapi_tags=[{"name": "books", "description": "The catalogue"}, {"name": "orders", "description": "Buying books"}])
openhood(app)


class Book(BaseModel):
    id: int
    title: str
    author: str
    price: float
    stock: int


class Order(BaseModel):
    book_id: int
    quantity: int = Field(1, ge=1, le=10)
    card: str = Field(..., description="Card number")


class Receipt(BaseModel):
    order_id: int
    book: str
    total: float
    payment: str


def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    return db


def setup():
    with closing(connect()) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS book (id INTEGER PRIMARY KEY, title TEXT, author TEXT, price REAL, stock INTEGER)")
        db.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, book_id INTEGER, quantity INTEGER, total REAL, payment TEXT)")
        if not db.execute("SELECT count(*) FROM book").fetchone()[0]:
            db.executemany("INSERT INTO book (title, author, price, stock) VALUES (?, ?, ?, ?)", [
                ("Dune", "Frank Herbert", 12.5, 40), ("The Hobbit", "J. R. R. Tolkien", 9.9, 0), ("Neuromancer", "William Gibson", 11.0, 70)])


setup()


def find_book(book_id: int) -> Book:
    with closing(connect()) as db:
        row = db.execute("SELECT * FROM book WHERE id = ?", (book_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "no such book")
    return Book(**row)


def total_price(book: Book, quantity: int) -> float:
    total = book.price * quantity
    if quantity >= 3:
        total *= 0.9
    return round(total, 2)


def pay(amount: float, card: str) -> str:
    answer = httpx.post(f"{PAYMENTS}/v1/charges", json={"amount": amount, "card": card}, headers={"Authorization": f"Bearer {PAYMENTS_KEY}"})
    answer.raise_for_status()
    return answer.json()["id"]


def save_order(book: Book, quantity: int, total: float, payment: str) -> int:
    with closing(connect()) as db, db:
        db.execute("UPDATE book SET stock = stock - ? WHERE id = ?", (quantity, book.id))
        return db.execute("INSERT INTO orders (book_id, quantity, total, payment) VALUES (?, ?, ?, ?)",
                          (book.id, quantity, total, payment)).lastrowid


@app.get("/books", tags=["books"], summary="List the books")
def list_books(author: str | None = None) -> list[Book]:
    with closing(connect()) as db:
        rows = db.execute("SELECT * FROM book").fetchall()
    books = [Book(**r) for r in rows]
    return [b for b in books if author is None or author.lower() in b.author.lower()]


@app.get("/books/{book_id}", tags=["books"], summary="Get one book")
def get_book(book_id: int) -> Book:
    return find_book(book_id)


@app.post("/orders", tags=["orders"], summary="Buy a book")
def create_order(order: Order) -> Receipt:
    book = find_book(order.book_id)
    if book.stock < order.quantity:
        raise HTTPException(409, "not enough stock")
    total = total_price(book, order.quantity)
    try:
        payment = pay(total, order.card)
    except httpx.HTTPStatusError:
        raise HTTPException(402, "payment refused")
    order_id = save_order(book, order.quantity, total, payment)
    return Receipt(order_id=order_id, book=book.title, total=total, payment=payment)
