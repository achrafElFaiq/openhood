from fastapi import FastAPI
from openhood import openhood
from starlette.middleware.gzip import GZipMiddleware

app = FastAPI()
shop = FastAPI()


@shop.get("/items/{n}")
def item(n: int):
    return n


@app.get("/last/request")
def last():
    return "last"


app.mount("/shop", GZipMiddleware(shop))
openhood(app)
