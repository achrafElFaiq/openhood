import time
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.staticfiles import StaticFiles

from cinema.backoffice.app import backoffice
from cinema.public.app import app as public_app
from cinema.visits import count_visit

app = FastAPI(title="Cinema", dependencies=[Depends(count_visit)])


@app.middleware("http")
async def add_timing(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Elapsed"] = f"{time.perf_counter() - started:.4f}"
    return response


@app.get("/")
async def home():
    return {"public": "/public/docs", "backoffice": "/backoffice/docs"}


app.mount("/public", public_app)
app.mount("/backoffice", backoffice)
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
