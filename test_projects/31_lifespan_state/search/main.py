from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, Request

from search.cache import ResultCache, connect
from search.engine import SearchEngine
from search.index import load_index
from search.prices import PriceClient


@asynccontextmanager
async def lifespan(app: FastAPI):
    redis = await connect()
    app.state.index = load_index()
    app.state.engine = SearchEngine(app.state.index, ResultCache(redis))
    async with httpx.AsyncClient(base_url="http://prices.test") as http:
        yield {"prices": PriceClient(http)}
    await app.state.engine.close()


app = FastAPI(title="Product search", lifespan=lifespan)


def get_engine(request: Request) -> SearchEngine:
    return request.app.state.engine


@app.get("/search")
async def search(q: str, engine: SearchEngine = Depends(get_engine)):
    return {"hits": await engine.search(q)}


@app.get("/products/{sku}")
async def product(sku: str, request: Request):
    item = request.app.state.index.lookup(sku)
    price = await request.state.prices.current(sku)
    return {"sku": sku, "name": item, "price": price}


@app.get("/stats")
def stats(request: Request):
    return request.app.state.index.stats()
