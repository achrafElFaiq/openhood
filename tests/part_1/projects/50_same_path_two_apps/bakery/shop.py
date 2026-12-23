from typing import Annotated

from fastapi import Depends, FastAPI

from bakery import orders
from bakery.paging import Page

PRODUCTS = ["baguette", "croissant", "rye bread"]

app = FastAPI(title="Bakery shop")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/products")
def list_products(page: Annotated[Page, Depends()]):
    return page.cut(PRODUCTS)


@app.post("/orders", status_code=201)
def order(product: str, quantity: int = 1):
    return orders.place(product, quantity)
