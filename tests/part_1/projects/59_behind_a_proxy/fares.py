import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from openhood import openhood
from starlette.middleware.trustedhost import TrustedHostMiddleware

app = FastAPI(
    title="Fares",
    root_path="/transport/v2",
    servers=[{"url": "https://fares.example", "description": "Production"}],
)
app.add_middleware(CORSMiddleware, allow_origins=["https://map.example"], allow_methods=["*"])
app.add_middleware(GZipMiddleware, minimum_size=100)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def timing(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["x-slow"] = str(time.perf_counter() - started > 5)
    return response


@app.get("/fares")
def list_fares(from_: str, to: str = "centre"):
    return [{"from": from_, "to": to, "price": 2.1}] * 10


@app.get("/zones")
def zones():
    return ["1", "2"] * 60


openhood(app)
openhood(app)
