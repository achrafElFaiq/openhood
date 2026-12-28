from contextlib import asynccontextmanager

from fastapi import FastAPI

from booking.db import ensure_schema, make_engine
from booking.routers import rooms
from booking.timing import log_duration


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.engine = make_engine()
    ensure_schema(app.state.engine)
    yield
    app.state.engine.dispose()


app = FastAPI(title="Hotel booking", lifespan=lifespan)
app.middleware("http")(log_duration)
app.include_router(rooms.router)
