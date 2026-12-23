from fastapi import Depends, FastAPI

from bakery import orders, ovens
from bakery.paging import Page

app = FastAPI(title="Bakery kitchen")


@app.get("/health")
def kitchen_health():
    return {"status": "ok" if ovens.all_hot() else "cold"}


@app.get("/orders")
def orders_to_bake(page: Page = Depends(Page)):
    return page.cut(orders.waiting())
