"""A shop: routes that work, that fail, that are never called, errors handled and not handled, outside calls."""
import os

import httpx
from fastapi import FastAPI, HTTPException
from openhood import openhood

app = FastAPI(title="Shop", version="1.2", summary="Sells fruit.", description="Orders and stock.")
openhood(app)

OUTSIDE = os.environ.get("OUTSIDE_URL", "")
OUTSIDE_2 = os.environ.get("OUTSIDE_URL_2", "")


def price():
    return 3


def load_stock():
    return httpx.get(OUTSIDE + "/stock").json()


def ask_bank():
    return httpx.get(OUTSIDE_2 + "/bank").json()


def refuse(item_id):
    raise HTTPException(404, f"no item {item_id}")


def divide():
    return 1 / 0


def safe_divide():
    try:
        return divide()
    except ZeroDivisionError:
        return 0


@app.get("/items")
def items():
    return {"price": price()}


@app.get("/items/{item_id}")
def item(item_id: int):
    refuse(item_id)


@app.get("/crash")
def crash():
    return divide()


@app.get("/handled")
def handled():
    return safe_divide()


@app.get("/stock")
def stock():
    return load_stock()


@app.get("/pay")
def pay():
    load_stock()
    load_stock()
    return ask_bank()


@app.post("/orders")
def order(quantity: int):
    return {"quantity": quantity}


@app.delete("/orders")
def delete_orders():
    return {}
