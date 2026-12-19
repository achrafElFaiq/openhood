import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
@asynccontextmanager
async def life(app):
    raise RuntimeError("no database")
    yield
app = FastAPI(lifespan=life)
@app.get("/x")
def x(): return 1
if os.environ.get("USE_OPENHOOD", "1") == "1":
    from openhood import openhood
    openhood(app, port=int(os.environ["DASH"]))
